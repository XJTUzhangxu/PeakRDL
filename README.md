[![Documentation Status](https://readthedocs.org/projects/peakrdl/badge/?version=latest)](http://peakrdl.readthedocs.io)
[![build](https://github.com/SystemRDL/PeakRDL/workflows/build/badge.svg)](https://github.com/SystemRDL/PeakRDL/actions?query=workflow%3Abuild+branch%3Amain)
[![Coverage Status](https://coveralls.io/repos/github/SystemRDL/PeakRDL/badge.svg?branch=main)](https://coveralls.io/github/SystemRDL/PeakRDL?branch=main)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/peakrdl.svg)](https://pypi.org/project/peakrdl)

# PeakRDL

PeakRDL is a free and open-source control & status register (CSR) generator
toolchain. This project provides a command-line tool that unifies many aspects
of register automation such as generating Verilog CSR RTL, compiling a
C register abstraction layer, and many more. PeakRDL is centered around the
SystemRDL register description language, but is also capable of working with
other CSR specifications like IP-XACT.

This tool can:

* Process SystemRDL 2.0 register descriptions.
* Generate synthesizable SystemVerilog RTL register blocks.
* Generate a C register abstraction header for software.
* Import & export IP-XACT XML.
* Create rich and dynamic HTML documentation.
* Build a UVM register model abstraction layer.
* Extend this tool with your own plugin.
* ... or use one of the many [community plugins](https://peakrdl.readthedocs.io/en/latest/community.html)


## Documentation
See the [PeakRDL Documentation](https://peakrdl.readthedocs.io) for more details.

## Generate a register block with ECC

The `regblock-ecc` exporter runs on PeakRDL CLI 1.5.0 and uses
PeakRDL-regblock 1.2.0 to generate SystemVerilog. This version uses continuous
assignments into `readback_array` followed by a bitwise OR reduction.

Install the local toolchain with `python -m pip install ./peakrdl-cli ./peakrdl`.
Generate RTL with the following command.

```sh
peakrdl regblock-ecc design.rdl -o rtl --cpuif apb3-flat
```

To run directly from a checkout without installing the local packages, install
the generator dependencies in your Python environment and run these commands
from the repository root in PowerShell.

```powershell
python -m pip install "peakrdl-regblock==1.2.0" "jinja2>=3.0"
$env:PYTHONPATH = "$PWD\peakrdl-cli\src"
python -m peakrdl --peakrdl-cfg .\peakrdl-ecc.toml regblock-ecc .\design.rdl -o .\rtl --cpuif apb3-flat
```

Each internal 32-bit register with stored fields gets an encoder, a decoder,
and seven check bits in `ecc_storage`. The check bits share the data's update
edge and cover the post-update contents, including fields that hold their
previous value. Unstored fields and holes contribute zero to the ECC word.
Other register widths and external registers use the standard RTL.

Tie `ecc_decode_en` high for corrected software reads, or low to bypass
correction. Single-bit data errors are corrected in readback. Double-bit
errors return the received data and assert the internal decoder's
`double_err` signal. Decoder status is available in each generated ECC
instance's scope. The check bits do not occupy software-visible addresses.
Asynchronously reset registers require all stored fields to share the same
reset signal and have constant reset values.

## Check and switch PeakRDL versions

PeakRDL CLI and PeakRDL-regblock are separate Python packages. In the
source-checkout workflow above, `PYTHONPATH` selects the local CLI and the
current Python environment supplies the installed register generator.

From the same PowerShell session used to generate RTL, check the CLI version,
the installed packages, and the actual import locations.

```powershell
python -m peakrdl --version
python -m pip show peakrdl peakrdl-cli peakrdl-regblock
python -c "import peakrdl, peakrdl_regblock; print(peakrdl.__file__); print(peakrdl_regblock.__version__, peakrdl_regblock.__file__)"
```

When running the CLI from source, point `PYTHONPATH` at the
`peakrdl-cli\src` directory of the checkout for the CLI version you want.
The CLI version for this checkout is defined in
[`peakrdl-cli/src/peakrdl/__about__.py`](peakrdl-cli/src/peakrdl/__about__.py).

To switch the installed register generator to the ECC-compatible version,
run the following command with the same Python interpreter used for RTL
generation.

```powershell
python -m pip install "peakrdl-regblock==1.2.0"
python -c "import peakrdl_regblock; print(peakrdl_regblock.__version__)"
```

Use a separate Python environment to try another generator version with the
standard `regblock` command. The local `regblock-ecc` exporter requires
`peakrdl-regblock 1.2.0` and verifies the loaded version before exporting.
To migrate ECC to another generator release, update the dependency in
[`peakrdl/pyproject.toml`](peakrdl/pyproject.toml), adapt the exporter and its
version check, then rerun the ECC regression tests.
