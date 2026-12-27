// Round-robin arbiter for four clients. The last winner gets the lowest priority.
module arbiter (
    input  wire       clk, rst,
    input  wire [3:0] req,
    input  wire       take,
    output reg  [1:0] sel,
    output wire       any
);
    reg [1:0] last;
    wire [1:0] p1 = last + 2'd1;
    wire [1:0] p2 = last + 2'd2;
    wire [1:0] p3 = last + 2'd3;

    assign any = |req;

    always @(*) begin
        if      (req[p1]) sel = p1;
        else if (req[p2]) sel = p2;
        else if (req[p3]) sel = p3;
        else              sel = last;
    end

    always @(posedge clk) begin
        if (rst)
            last <= 2'd3;
        else if (take && any)
            last <= sel;
    end
endmodule
