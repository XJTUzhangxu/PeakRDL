from peakrdl_ecc import EccRegblockExporter
from peakrdl_regblock.cpuif.passthrough import PassthroughCpuif
from peakrdl_regblock.udps import ALL_UDPS
from systemrdl import RDLCompiler


def compile_rdl(source):
    compiler = RDLCompiler()
    for udp in ALL_UDPS:
        compiler.register_udp(udp, soft=False)
    compiler.compile_file(str(source))
    return compiler.elaborate()


def test_ecc_array_readback_and_partial_updates(tmp_path):
    source = tmp_path / "ecc.rdl"
    source.write_text("""
        addrmap ecc_test #(string ext_hdl_path = "ext_block") {
            reg {
                field { sw = rw; hw = r; } lower[7:0] = 8'h5a;
                field { sw = rw; hw = w; we; } upper[31:24] = 8'hc3;
            } words[4] @ 0x0;
            reg {
                regwidth = 16;
                accesswidth = 16;
                field { sw = rw; hw = r; } data[15:0] = 0;
            } narrow @ 0x10;
        };
    """, encoding="utf-8")
    EccRegblockExporter().export(
        compile_rdl(source), str(tmp_path),
        cpuif_cls=PassthroughCpuif,
        default_reset_async=True,
        retime_read_fanin=True,
    )
    rtl = (tmp_path / "ecc_test.sv").read_text(encoding="utf-8")
    package = (tmp_path / "ecc_test_pkg.sv").read_text(encoding="utf-8")
    assert 'localparam ext_hdl_path = "ext_block";' in package
    assert rtl.count("ecc_test_ecc_encode u_encode") == 1  # Inside a generate loop.
    assert rtl.count("ecc_test_ecc_decode u_decode") == 1
    assert "input wire ecc_decode_en" in rtl
    assert "logic [6:0] check;" in rtl
    assert ".ecc_bypass(!ecc_decode_en)" in rtl
    assert "field_combo.words[i0].lower.load_next ? field_combo.words[i0].lower.next" in rtl
    assert "field_combo.words[i0].upper.load_next ? field_combo.words[i0].upper.next" in rtl
    assert "ecc_storage.words[i0].check <= 7'd" in rtl
    assert "logic [31:0] readback_array[5];" in rtl
    assert "assign readback_array[i0 * 1 + 0][7:0]" in rtl
    assert "? ecc_storage.words[i0].decoded.lower : '0;" in rtl
    assert "? field_storage.narrow.data.value : '0;" in rtl
    assert "readback_data_var |= readback_array[i];" in rtl


def test_ecc_buffer_capture_uses_decoded_fields(tmp_path):
    source = tmp_path / "capture.rdl"
    source.write_text("""
        addrmap capture {
            signal { activehigh; } snapshot;
            reg {
                buffer_reads = true;
                rbuffer_trigger = snapshot;
                field { sw = rw; hw = r; } reversed[0:7] = 8'h52;
            } word;
        };
    """, encoding="utf-8")
    EccRegblockExporter().export(
        compile_rdl(source), str(tmp_path),
        cpuif_cls=PassthroughCpuif,
    )
    rtl = (tmp_path / "capture.sv").read_text(encoding="utf-8")
    assert "rbuf_storage.word.data[7:0] <= {<<{ecc_storage.word.decoded.reversed}};" in rtl
    assert "? rbuf_storage.word.data : '0;" in rtl
    assert "if (field_combo.word.reversed.load_next || rst)" in rtl
