from copy import copy
from json import dumps
from pathlib import Path

from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader, pass_context
from peakrdl_regblock import __version__ as regblock_version
from peakrdl_regblock.dereferencer import Dereferencer
from peakrdl_regblock.exporter import RegblockExporter
from peakrdl_regblock.identifier_filter import kw_filter
from peakrdl_regblock.read_buffering import ReadBuffering
from peakrdl_regblock.readback import Readback
from systemrdl.node import FieldNode

from .logic import DATA_POSITIONS, MASKS, EccLogic, ecc_path


class ReadDereferencer(Dereferencer):
    def get_value(self, obj, width=None):
        if isinstance(obj, FieldNode) and obj.implements_storage:
            if obj.parent.get_path() in self.exp.ecc.registers:
                return f"{ecc_path(self.exp, obj.parent)}.decoded.{kw_filter(obj.inst_name)}"
        return super().get_value(obj, width)


class DecodedReadBuffering(ReadBuffering):
    def get_trigger(self, node):
        return self.exp.original_read_buffering.get_trigger(node)


class EccRegblockExporter(RegblockExporter):
    """Export the upstream block with SECDED on its local 32-bit storage."""

    def __init__(self):
        super().__init__()
        self.jj_env.loader = ChoiceLoader([
            DictLoader({
                "module_tmpl.sv": "{{ render_ecc_module() }}",
                "package_tmpl.sv": "{{ render_ecc_package() }}",
            }),
            FileSystemLoader(str(Path(__file__).parent)),
            self.jj_env.loader,
        ])
        self.jj_env.globals["render_ecc_module"] = self._render_module
        self.jj_env.globals["render_ecc_package"] = self._render_package

    def export(self, node, output_dir, **kwargs):
        if regblock_version != "1.2.0":
            node.env.msg.fatal(
                "regblock-ecc requires peakrdl-regblock 1.2.0 for array readback. "
                f"The loaded version is {regblock_version}."
            )
        super().export(node, output_dir, **kwargs)

    @pass_context
    def _render_package(self, context):
        package = self.jj_env.get_template("base:package_tmpl.sv").render(context.get_all())
        # Regblock 1.2.0 emits string parameter values without quotes.
        for param in self.ds.top_node.inst.parameters:
            value = param.get_value()
            if isinstance(value, str):
                package = package.replace(
                    f"    localparam {param.name} = {value};\n",
                    f"    localparam {param.name} = {dumps(value, ensure_ascii=False)};\n",
                    1,
                )
        return package

    @pass_context
    def _render_module(self, context):
        self.ecc = EccLogic(self)
        values = context.get_all().copy()
        if not self.ecc.registers:
            return self.jj_env.get_template("base:module_tmpl.sv").render(values)

        read_exporter = copy(self)
        read_exporter.dereferencer = ReadDereferencer(read_exporter)
        read_exporter.original_read_buffering = self.read_buffering
        read_exporter.read_buffering = DecodedReadBuffering(read_exporter)
        values.update(
            field_logic=self.ecc,
            read_buffering=read_exporter.read_buffering,
            readback_implementation=Readback(read_exporter).get_implementation(),
        )
        block = self.jj_env.get_template("base:module_tmpl.sv").render(values)
        modules = self.jj_env.get_template("ecc32.sv").render(
            module=self.ds.module_name,
            masks=MASKS,
            positions=enumerate(DATA_POSITIONS),
        )
        return block + "\n\n" + modules + "\n"

    def get_module_port_list(self):
        ports = super().get_module_port_list()
        if self.ecc.registers:
            ports += ",\n\ninput wire ecc_decode_en"
        return ports
