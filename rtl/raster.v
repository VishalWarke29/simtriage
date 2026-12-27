// Rasterizer: walks the bounding box of a triangle, one pixel per clock, and
// marks a pixel as covered when it is on the inner side of all three edges.
module raster (
    input  wire       clk, rst,
    input  wire       start,
    input  wire [3:0] x0, y0, x1, y1, x2, y2,
    output reg        busy,
    output wire       pix_valid,
    output wire [3:0] pix_x, pix_y,
    output wire       last_pixel
);
    reg [3:0] ax, ay, bx, by, cx, cy;
    reg [3:0] x, y, xmin, xmax, ymax;

    function [3:0] min3(input [3:0] a, input [3:0] b, input [3:0] c);
        min3 = (a < b) ? ((a < c) ? a : c) : ((b < c) ? b : c);
    endfunction

    function [3:0] max3(input [3:0] a, input [3:0] b, input [3:0] c);
        max3 = (a > b) ? ((a > c) ? a : c) : ((b > c) ? b : c);
    endfunction

    function signed [10:0] edge_fn(input [3:0] px, input [3:0] py, input [3:0] qx,
                                   input [3:0] qy, input [3:0] rx, input [3:0] ry);
        reg signed [5:0] dx, dy, ex, ey;
        begin
            dx = $signed({2'b0, qx}) - $signed({2'b0, px});
            dy = $signed({2'b0, qy}) - $signed({2'b0, py});
            ex = $signed({2'b0, rx}) - $signed({2'b0, px});
            ey = $signed({2'b0, ry}) - $signed({2'b0, py});
            edge_fn = dx * ey - dy * ex;
        end
    endfunction

    wire signed [10:0] area = edge_fn(ax, ay, bx, by, cx, cy);
    wire signed [10:0] e0 = edge_fn(ax, ay, bx, by, x, y);
    wire signed [10:0] e1 = edge_fn(bx, by, cx, cy, x, y);
    wire signed [10:0] e2 = edge_fn(cx, cy, ax, ay, x, y);

    wire inside_pos = (e0 >= 0) && (e1 >= 0) && (e2 >= 0);
    wire inside_neg = (e0 <= 0) && (e1 <= 0) && (e2 <= 0);

    assign pix_valid  = busy && ((area > 0) ? inside_pos : (area < 0) ? inside_neg : 1'b0);
    assign pix_x      = x;
    assign pix_y      = y;
    assign last_pixel = busy && (x == xmax) && (y == ymax);

    always @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
        end else if (start) begin
            {ax, ay, bx, by, cx, cy} <= {x0, y0, x1, y1, x2, y2};
            xmin <= min3(x0, x1, x2);
            xmax <= max3(x0, x1, x2);
            ymax <= max3(y0, y1, y2);
            x    <= min3(x0, x1, x2);
            y    <= min3(y0, y1, y2);
            busy <= 1'b1;
        end else if (busy) begin
            if (last_pixel)
                busy <= 1'b0;
            else if (x == xmax) begin
                x <= xmin;
                y <= y + 1'b1;
            end else
                x <= x + 1'b1;
        end
    end
endmodule
