// Command queue: one per client. A write when full and a read when empty are ignored.
module fifo #(parameter W = 40, parameter D = 4, parameter A = 2) (
    input  wire         clk, rst,
    input  wire         wr,
    input  wire [W-1:0] din,
    input  wire         rd,
    output wire [W-1:0] dout,
    output wire         full, empty
);
    reg [W-1:0] mem [0:D-1];
    reg [A-1:0] wp, rp;
    reg [A:0]   count;

    wire do_wr = wr && !full;
    wire do_rd = rd && !empty;

    assign full  = (count == D);
    assign empty = (count == 0);
    assign dout  = mem[rp];

    always @(posedge clk) begin
        if (rst) begin
            wp <= 0;
            rp <= 0;
            count <= 0;
        end else begin
            if (do_wr) begin
                mem[wp] <= din;
                wp <= wp + 1'b1;
            end
            if (do_rd)
                rp <= rp + 1'b1;
            count <= count + do_wr - do_rd;
        end
    end
endmodule
