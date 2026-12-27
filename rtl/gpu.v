// A very small graphics pipeline: four command queues, an arbiter, a rasterizer,
// a blend unit and a 16x16 framebuffer.
module gpu (
    input  wire         clk, rst,
    input  wire [3:0]   cmd_wr,
    input  wire [159:0] cmd_data,
    output wire [3:0]   cmd_full,
    output wire         take,
    output wire [1:0]   take_id,
    output wire [39:0]  take_cmd,
    output reg          wb_valid,
    output reg  [7:0]   wb_addr,
    output wire [7:0]   wb_data,
    output wire         idle,
    output reg  [15:0]  tri_count,
    output reg  [15:0]  pix_count
);
    // Command: {x0, y0, x1, y1, x2, y2, color, alpha}
    wire [3:0]  empty;
    wire [39:0] head [0:3];
    wire        any, busy, pix_valid, last_pixel;
    wire [3:0]  px, py;

    genvar g;
    generate
        for (g = 0; g < 4; g = g + 1) begin : q
            fifo u_fifo (.clk(clk), .rst(rst), .wr(cmd_wr[g]), .din(cmd_data[g*40 +: 40]),
                         .rd(take && take_id == g), .dout(head[g]),
                         .full(cmd_full[g]), .empty(empty[g]));
        end
    endgenerate

    arbiter u_arb (.clk(clk), .rst(rst), .req(~empty), .take(take), .sel(take_id), .any(any));

    assign take     = any && !busy;
    assign take_cmd = head[take_id];

    raster u_raster (.clk(clk), .rst(rst), .start(take),
                     .x0(take_cmd[39:36]), .y0(take_cmd[35:32]), .x1(take_cmd[31:28]),
                     .y1(take_cmd[27:24]), .x2(take_cmd[23:20]), .y2(take_cmd[19:16]),
                     .busy(busy), .pix_valid(pix_valid), .pix_x(px), .pix_y(py),
                     .last_pixel(last_pixel));

    reg [7:0] color, alpha;
    always @(posedge clk)
        if (take) {color, alpha} <= take_cmd[15:0];

    // Stage 1 reads the framebuffer, stage 2 blends, stage 3 writes back.
    reg [7:0] fb [0:255];
    reg       s2_valid;
    reg [7:0] s2_addr, s2_dst, s2_src, s2_alpha;
    reg [7:0] wb_reg;
    wire [7:0] addr = {py, px};
    wire [7:0] blended;

    // A pixel still in the pipeline has not reached the framebuffer yet, so take it from there.
    wire hit_s2 = s2_valid && (s2_addr == addr);
    wire hit_wb = wb_valid && (wb_addr == addr);

    blend u_blend (.src(s2_src), .dst(s2_dst), .alpha(s2_alpha), .result(blended));

    assign wb_data = wb_reg;
    assign idle    = !any && !busy && !s2_valid && !wb_valid;

    integer i;
    always @(posedge clk) begin
        if (rst) begin
            s2_valid  <= 1'b0;
            wb_valid  <= 1'b0;
            tri_count <= 16'd0;
            pix_count <= 16'd0;
            for (i = 0; i < 256; i = i + 1) fb[i] <= 8'd0;
        end else begin
            s2_valid <= pix_valid;
            s2_addr  <= addr;
            s2_dst   <= hit_s2 ? blended : hit_wb ? wb_reg : fb[addr];
            s2_src   <= color;
            s2_alpha <= alpha;
            wb_valid <= s2_valid;
            wb_addr  <= s2_addr;
            wb_reg   <= blended;
            if (wb_valid) fb[wb_addr] <= wb_reg;
            if (take)      tri_count <= tri_count + 1'b1;
            if (pix_valid) pix_count <= pix_count + 1'b1;
        end
    end
endmodule
