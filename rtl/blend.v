// Blend unit: result = src * alpha + dst * (1 - alpha), rounded, on 8-bit color.
module blend (
    input  wire [7:0] src, dst, alpha,
    output wire [7:0] result
);
    wire [8:0]  a   = {1'b0, alpha} + alpha[7];
    wire [8:0]  na  = 9'd256 - a;
    wire [17:0] sum = src * a + dst * na + 18'd128;

    assign result = sum[15:8];
endmodule
