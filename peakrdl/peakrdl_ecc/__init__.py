from peakrdl_regblock.__peakrdl__ import Exporter as BaseExporter

from .exporter import EccRegblockExporter


class Exporter(BaseExporter):
    short_desc = "Generate a SystemVerilog register block with SECDED ECC"

    def do_export(self, top_node, options):
        external = {
            kind.strip().lower()
            for kind in (options.rt_external or "").split(",")
            if kind.strip()
        }
        unknown = external - {"reg", "regfile", "mem", "addrmap", "all"}
        if unknown:
            top_node.env.msg.fatal("Invalid --rt-external values: " + ", ".join(sorted(unknown)))

        reset = options.default_reset or self.cfg["default_reset"] or "rst"
        EccRegblockExporter().export(
            top_node,
            options.output,
            cpuif_cls=self.get_cpuifs()[options.cpuif],
            module_name=options.module_name,
            package_name=options.package_name,
            reuse_hwif_typedefs=options.type_style == "lexical",
            retime_read_fanin=options.rt_read_fanin,
            retime_read_response=options.rt_read_response,
            retime_external_reg=bool(external & {"reg", "all"}),
            retime_external_regfile=bool(external & {"regfile", "all"}),
            retime_external_mem=bool(external & {"mem", "all"}),
            retime_external_addrmap=bool(external & {"addrmap", "all"}),
            generate_hwif_report=options.hwif_report,
            address_width=options.addr_width,
            default_reset_activelow=reset.endswith("_n"),
            default_reset_async=reset.startswith("a"),
            err_if_bad_addr=options.err_if_bad_addr or self.cfg["err_if_bad_addr"],
            err_if_bad_rw=options.err_if_bad_rw or self.cfg["err_if_bad_rw"],
        )
