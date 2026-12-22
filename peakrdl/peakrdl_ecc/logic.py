from peakrdl_regblock.forloop_generator import RDLForLoopGenerator
from peakrdl_regblock.identifier_filter import kw_filter
from peakrdl_regblock.struct_generator import RDLStructGenerator
from peakrdl_regblock.utils import do_bitswap, get_indexed_path
from systemrdl.walker import WalkerAction


# Hamming positions 1, 2, 4, 8, 16, and 32 are reserved for parity.
DATA_POSITIONS = tuple(pos for pos in range(1, 39) if pos & (pos - 1))
MASKS = tuple(
    sum(1 << bit for bit, pos in enumerate(DATA_POSITIONS) if pos & (1 << parity))
    for parity in range(6)
)


def ecc_path(exp, reg):
    return "ecc_storage." + get_indexed_path(exp.ds.top_node, reg)


class EccStorage(RDLStructGenerator):
    def __init__(self):
        super().__init__()
        self.registers = set()

    def enter_AddressableComponent(self, node):
        if node.external:
            return WalkerAction.SkipDescendants
        return WalkerAction.Continue

    def enter_Reg(self, node):
        super().enter_Reg(node)
        if node.external:
            return WalkerAction.SkipDescendants
        fields = [field for field in node.fields() if field.implements_storage]
        if fields and node.get_property("regwidth") == 32:
            self.registers.add(node.get_path())
            self.add_member("check", 7)
            self.push_struct("decoded")
            for field in fields:
                self.add_member(kw_filter(field.inst_name), field.width)
            self.pop_struct()
        return WalkerAction.SkipDescendants


class EccLogic(RDLForLoopGenerator):
    i_type = "genvar"

    def __init__(self, exp):
        super().__init__()
        self.exp = exp
        self.field_logic = exp.field_logic
        storage = EccStorage()
        self.storage = storage.get_struct(exp.ds.top_node, "ecc_storage_t")
        self.registers = storage.registers
        self.instance_index = 0

    def get_combo_struct(self):
        return self.field_logic.get_combo_struct()

    def get_storage_struct(self):
        return self.field_logic.get_storage_struct()

    def get_implementation(self):
        return "\n\n".join((
            self.field_logic.get_implementation(),
            self.storage + "\necc_storage_t ecc_storage;",
            self.get_content(self.exp.ds.top_node),
        ))

    def enter_AddressableComponent(self, node):
        super().enter_AddressableComponent(node)
        if node.external:
            return WalkerAction.SkipDescendants
        return WalkerAction.Continue

    def enter_Reg(self, node):
        if node.get_path() in self.registers:
            self.add_content(self.render_register(node))
        return WalkerAction.SkipDescendants

    def render_register(self, node):
        fields = [field for field in node.fields() if field.implements_storage]
        deref = self.exp.dereferencer
        resets = [field.get_property("reset") for field in fields]
        signals = [field.get_property("resetsignal") for field in fields]
        async_flags = [
            reset is not None and deref.get_always_ff_event(signal) != "@(posedge clk)"
            for reset, signal in zip(resets, signals)
        ]
        async_reset = any(async_flags)
        if async_reset and (
            not all(async_flags)
            or any(signal != signals[0] for signal in signals)
            or any(not isinstance(reset, int) for reset in resets)
        ):
            node.env.msg.fatal(
                "ECC requires all stored fields of an asynchronously reset register "
                "to share one reset signal and have constant reset values.",
                node.inst_src_ref,
            )

        path = ecc_path(self.exp, node)
        assignments = []
        enables = []
        reset_word = 0
        for field, reset, signal in zip(fields, resets, signals):
            stored = self.field_logic.get_storage_identifier(field)
            load = self.field_logic.get_field_combo_identifier(field, "load_next")
            nxt = self.field_logic.get_field_combo_identifier(field, "next")
            enables.append(load)
            if reset is not None and not async_reset:
                reset_active = deref.get_resetsignal(signal)
                enables.append(reset_active)
                next_value = f"{reset_active} ? {deref.get_value(reset, field.width)} : {load} ? {nxt} : {stored}"
            else:
                next_value = f"{load} ? {nxt} : {stored}"

            suffix = f"[{field.high}:{field.low}]"
            if field.msb < field.lsb:
                stored = do_bitswap(stored)
                next_value = f"{{<<{{({next_value})}}}}"
                decoded = do_bitswap("decoded_word" + suffix)
            else:
                decoded = "decoded_word" + suffix
            if async_reset:
                value = deref.get_value(reset, field.width)
                if field.msb < field.lsb:
                    value = do_bitswap(value)
                reset_word |= value.value << field.low

            assignments.append((suffix, stored, next_value, kw_filter(field.inst_name), decoded))

        # Use the encoder's parity masks to compute the constant async reset value.
        reset_check = 0
        if async_reset:
            for parity, mask in enumerate(MASKS):
                reset_check |= (bin(reset_word & mask).count("1") % 2) << parity
            overall_parity = (bin(reset_word).count("1") + bin(reset_check).count("1")) % 2
            reset_check |= overall_parity << 6

        self.instance_index += 1
        return self.exp.jj_env.get_template("ecc_register.sv").render(
            path=path,
            index=self.instance_index,
            module=self.exp.ds.module_name,
            assignments=assignments,
            enable=" || ".join(dict.fromkeys(enables)),
            async_reset=deref.get_resetsignal(signals[0]) if async_reset else None,
            event=deref.get_always_ff_event(signals[0]) if async_reset else "@(posedge clk)",
            reset_check=reset_check,
        )
