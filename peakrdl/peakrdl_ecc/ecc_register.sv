if (1) begin : ecc_reg_{{ index }}
    logic [31:0] stored_word;
    logic [31:0] next_word;
    logic [31:0] decoded_word;
    logic [6:0] next_check;
    logic err, single_err, double_err, corrected;
    logic [5:0] syndrome;

    always_comb begin
        stored_word = '0;
        next_word = '0;
        {%- for suffix, stored, next_value, field, decoded in assignments %}
        stored_word{{ suffix }} = {{ stored }};
        next_word{{ suffix }} = {{ next_value }};
        {%- endfor %}
    end
    {% for suffix, stored, next_value, field, decoded in assignments -%}
    assign {{ path }}.decoded.{{ field }} = {{ decoded }};
    {% endfor %}
    {{ module }}_ecc_encode u_encode (
        .data_i(next_word),
        .ecc_o(next_check)
    );
    {{ module }}_ecc_decode u_decode (
        .data_i(stored_word),
        .ecc_i({{ path }}.check),
        .ecc_bypass(!ecc_decode_en),
        .data_o(decoded_word),
        .err_o(err),
        .single_err_o(single_err),
        .double_err_o(double_err),
        .corrected_o(corrected),
        .syndrome_o(syndrome)
    );

    always_ff {{ event }} begin
        {%- if async_reset %}
        if ({{ async_reset }})
            {{ path }}.check <= 7'd{{ reset_check }};
        else if ({{ enable }})
        {%- else %}
        if ({{ enable }})
        {%- endif %}
            {{ path }}.check <= next_check;
    end
end
