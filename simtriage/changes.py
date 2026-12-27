"""Changes that can land in the design between two nightly regressions.

Each change replaces one piece of text in one file, so any set of them can be
applied together, and one can be taken out again. `bug` is the answer key. It is
used to score the triage and is never passed to it.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    id: str
    title: str
    file: str
    old: str
    new: str
    bug: bool = False


def ok(id, title, file, old, new):
    return Change(id, title, file, old, new)


def bug(id, title, file, old, new):
    return Change(id, title, file, old, new, bug=True)


HARMLESS = [
    ok("H01", "fifo: name the write condition the other way round", "fifo.v",
       "wire do_wr = wr && !full;", "wire do_wr = !full && wr;"),
    ok("H02", "fifo: compare count with a sized constant for empty", "fifo.v",
       "assign empty = (count == 0);", "assign empty = (count == 3'd0);"),
    ok("H03", "fifo: update the header comment", "fifo.v",
       "// Command queue: one per client.", "// Command queue, four entries deep: one per client."),
    ok("H04", "fifo: write the read pointer step with a sized literal", "fifo.v",
       "rp <= rp + 1'b1;", "rp <= rp + 2'd1;"),
    ok("H05", "arbiter: reduce the request bus with a compare", "arbiter.v",
       "assign any = |req;", "assign any = (req != 4'b0000);"),
    ok("H06", "arbiter: write the reset value in binary", "arbiter.v",
       "last <= 2'd3;", "last <= 2'b11;"),
    ok("H07", "arbiter: reorder the first priority sum", "arbiter.v",
       "wire [1:0] p1 = last + 2'd1;", "wire [1:0] p1 = 2'd1 + last;"),
    ok("H08", "raster: rename the comment on the bounding box walk", "raster.v",
       "// Rasterizer: walks", "// Triangle rasterizer: walks"),
    ok("H09", "raster: reorder the terms of the positive inside test", "raster.v",
       "wire inside_pos = (e0 >= 0) && (e1 >= 0) && (e2 >= 0);",
       "wire inside_pos = (e2 >= 0) && (e1 >= 0) && (e0 >= 0);"),
    ok("H10", "raster: step x with a sized literal", "raster.v",
       "x <= x + 1'b1;", "x <= x + 4'd1;"),
    ok("H11", "raster: simplify the min3 compare order", "raster.v",
       "min3 = (a < b) ? ((a < c) ? a : c) : ((b < c) ? b : c);",
       "min3 = (b < a) ? ((b < c) ? b : c) : ((a < c) ? a : c);"),
    ok("H12", "raster: write last_pixel with the y test first", "raster.v",
       "assign last_pixel = busy && (x == xmax) && (y == ymax);",
       "assign last_pixel = busy && (y == ymax) && (x == xmax);"),
    ok("H13", "blend: write one minus alpha with a hex constant", "blend.v",
       "9'd256 - a;", "9'h100 - a;"),
    ok("H14", "blend: note the rounding in the comment", "blend.v",
       "rounded, on 8-bit color.", "rounded to nearest, on 8-bit color."),
    ok("H15", "gpu: swap the operands of the take condition", "gpu.v",
       "assign take     = any && !busy;", "assign take     = !busy && any;"),
    ok("H16", "gpu: document the command layout", "gpu.v",
       "// Command: {x0,", "// Command word, 40 bits: {x0,"),
    ok("H17", "gpu: build the pixel address by hand", "gpu.v",
       "wire [7:0] addr = {py, px};", "wire [7:0] addr = {py[3:0], px[3:0]};"),
    ok("H18", "gpu: swap the operands of the write-back hit", "gpu.v",
       "wire hit_wb = wb_valid && (wb_addr == addr);",
       "wire hit_wb = (wb_addr == addr) && wb_valid;"),
    ok("H19", "gpu: count triangles with a sized literal", "gpu.v",
       "tri_count <= tri_count + 1'b1;", "tri_count <= tri_count + 16'd1;"),
    ok("H20", "gpu: reorder the idle terms", "gpu.v",
       "assign idle    = !any && !busy && !s2_valid && !wb_valid;",
       "assign idle    = !busy && !any && !wb_valid && !s2_valid;"),
    # These look risky in review but change nothing that can happen in this pipeline.
    ok("H21", "gpu: remove the stage 2 bypass, it never fires", "gpu.v",
       "hit_s2 ? blended : hit_wb", "hit_wb"),
    ok("H22", "gpu: compare only the column in the stage 2 hit", "gpu.v",
       "(s2_addr == addr);\n    wire hit_wb", "(s2_addr[3:0] == addr[3:0]);\n    wire hit_wb"),
    ok("H23", "blend: cut the sum to 16 bits", "blend.v",
       "wire [17:0] sum =", "wire [15:0] sum ="),
]

BUGS = [
    bug("B01", "fifo: raise full one entry early to ease timing", "fifo.v",
        "assign full  = (count == D);", "assign full  = (count == D + 1);"),
    bug("B02", "fifo: simplify the count update", "fifo.v",
        "count <= count + do_wr - do_rd;",
        "count <= do_wr ? count + 1'b1 : count - do_rd;"),
    bug("B03", "arbiter: keep the pointer when the bus is idle", "arbiter.v",
        "else if (take && any)", "else if (take && any && req[last])"),
    bug("B04", "arbiter: tidy the third priority term", "arbiter.v",
        "wire [1:0] p3 = last + 2'd3;", "wire [1:0] p3 = last + 2'd2;"),
    bug("B05", "raster: fix double-drawn shared edges", "raster.v",
        "(e0 <= 0) && (e1 <= 0) && (e2 <= 0);", "(e0 <= 0) && (e1 <= 0) && (e2 < 0);"),
    bug("B06", "raster: narrow the edge function to save area", "raster.v",
        "wire signed [10:0] e1 =", "wire signed [7:0] e1 ="),
    bug("B07", "raster: simplify the max3 compare", "raster.v",
        "max3 = (a > b) ? ((a > c) ? a : c) : ((b > c) ? b : c);",
        "max3 = (a > b) ? ((a > c) ? a : c) : b;"),
    bug("B08", "raster: end the walk on the last covered row", "raster.v",
        "if (last_pixel)\n                busy <= 1'b0;",
        "if (last_pixel || (x == xmax && y == ymax - 1'b1 && ymax == 4'd15))\n"
        "                busy <= 1'b0;"),
    bug("B09", "blend: drop the rounding term", "blend.v",
        "dst * na + 18'd128;", "dst * na;"),
    bug("B10", "blend: treat alpha as a plain fraction of 256", "blend.v",
        "{1'b0, alpha} + alpha[7];", "{1'b0, alpha};"),
    bug("B13", "gpu: count pixels at write-back", "gpu.v",
        "if (pix_valid) pix_count", "if (busy) pix_count"),
    bug("B14", "gpu: latch color one cycle later for timing", "gpu.v",
        "if (take) {color, alpha} <= take_cmd[15:0];",
        "if (take) {color, alpha} <= {take_cmd[15:8], take_cmd[7:0] & 8'hfe};"),
    bug("B15", "raster: treat thin triangles as empty", "raster.v",
        "(area > 0) ? inside_pos", "(area > 1) ? inside_pos"),
    bug("B11", "blend: stop alpha at 255 for full cover", "blend.v",
        "wire [8:0]  na  =", "wire [8:0]  na  = (alpha == 8'hff) ? 9'd1 :"),
    bug("B12", "arbiter: tidy the second priority term", "arbiter.v",
        "wire [1:0] p2 = last + 2'd2;", "wire [1:0] p2 = last + 2'd3;"),
    bug("B16", "gpu: cut the pixel counter to 9 bits", "gpu.v",
        "pix_count + 1'b1;", "{7'd0, pix_count[8:0] + 9'd1};"),
]

ALL = {c.id: c for c in HARMLESS + BUGS}
