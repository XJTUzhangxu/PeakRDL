module {{ module }}_ecc_encode (
    input  logic [31:0] data_i,
    output logic [6:0]  ecc_o
);
    {% for mask in masks -%}
    assign ecc_o[{{ loop.index0 }}] = ^(data_i & 32'h{{ "%08x"|format(mask) }});
    {% endfor -%}
    assign ecc_o[6] = ^{data_i, ecc_o[5:0]};
endmodule

module {{ module }}_ecc_decode (
    input  logic [31:0] data_i,
    input  logic [6:0]  ecc_i,
    input  logic        ecc_bypass,
    output logic [31:0] data_o,
    output logic        err_o,
    output logic        single_err_o,
    output logic        double_err_o,
    output logic        corrected_o,
    output logic [5:0]  syndrome_o
);
    logic [5:0] syndrome;
    logic overall_mismatch;

    {% for mask in masks -%}
    assign syndrome[{{ loop.index0 }}] =
        ^(data_i & 32'h{{ "%08x"|format(mask) }}) ^ ecc_i[{{ loop.index0 }}];
    {% endfor -%}
    assign overall_mismatch = ^{data_i, ecc_i};
    assign syndrome_o = ecc_bypass ? 6'b0 : syndrome;
    assign corrected_o = single_err_o;
    assign err_o = single_err_o | double_err_o;

    always_comb begin
        data_o = data_i;
        single_err_o = 1'b0;
        double_err_o = 1'b0;
        if (!ecc_bypass) begin
            if (overall_mismatch && (syndrome <= 6'd38)) begin
                single_err_o = 1'b1;
                case (syndrome)
                    {%- for bit, position in positions %}
                    6'd{{ position }}: data_o[{{ bit }}] = ~data_i[{{ bit }}];
                    {%- endfor %}
                    default: ; // Only a check bit was affected.
                endcase
            end else if (syndrome != 6'b0) begin
                double_err_o = 1'b1;
            end
        end
    end
endmodule
