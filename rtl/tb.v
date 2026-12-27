// Self-checking testbench. Four clients send random triangles; a reference model
// draws the same triangles and every checker reports its first few mismatches.
`timescale 1ns/1ps
module tb;
    reg clk = 0, rst = 1;
    always #5 clk = ~clk;

    reg  [3:0]   cmd_wr = 0;
    reg  [159:0] cmd_data = 0;
    wire [3:0]   cmd_full;
    wire         take, wb_valid, idle;
    wire [1:0]   take_id;
    wire [39:0]  take_cmd;
    wire [7:0]   wb_addr, wb_data;
    wire [15:0]  tri_count, pix_count;

    gpu dut (.clk(clk), .rst(rst), .cmd_wr(cmd_wr), .cmd_data(cmd_data), .cmd_full(cmd_full),
             .take(take), .take_id(take_id), .take_cmd(take_cmd), .wb_valid(wb_valid),
             .wb_addr(wb_addr), .wb_data(wb_data), .idle(idle), .tri_count(tri_count),
             .pix_count(pix_count));

    integer seed, errors, n_cmds, gap, size, solid, c, k, i;
    reg [8*16:1] test;

    // Reference model state
    reg [39:0] sent [0:255];           // client * 64 + index
    integer    n_sent [0:3], n_seen [0:3], waited [0:3];
    reg [7:0]  ref_fb [0:255];
    reg [15:0] expect_px [0:65535];    // {address, value} of every pixel in order
    integer    n_expect, n_got, ref_tris, quiet;

    task fail(input [8*8:1] tag, input integer a, input integer b, input integer d);
        begin
            errors = errors + 1;
            if (errors <= 12)
                $display("ERROR [%0s] @%0t: where=%0d expected=%0d got=%0d", tag, $time, a, b, d);
            if (errors == 12) begin
                $display("FAIL errors=12, stopped");
                $finish;
            end
        end
    endtask

    function integer edge_ref(input integer px, input integer py, input integer qx,
                              input integer qy, input integer rx, input integer ry);
        edge_ref = (qx - px) * (ry - py) - (qy - py) * (rx - px);
    endfunction

    function [7:0] blend_ref(input integer s, input integer d, input integer al);
        integer a;
        begin
            a = al + (al >= 128 ? 1 : 0);
            blend_ref = (s * a + d * (256 - a) + 128) / 256;
        end
    endfunction

    function integer low(input integer a, input integer b, input integer c);
        low = a <= b && a <= c ? a : b <= c ? b : c;
    endfunction

    function integer high(input integer a, input integer b, input integer c);
        high = a >= b && a >= c ? a : b >= c ? b : c;
    endfunction

    task draw_ref(input [39:0] m);
        integer x0, y0, x1, y1, x2, y2, x, y, w0, w1, w2, ar;
        reg [7:0] v;
        begin
            {x0, y0, x1, y1, x2, y2} = 0;
            x0 = m[39:36]; y0 = m[35:32]; x1 = m[31:28];
            y1 = m[27:24]; x2 = m[23:20]; y2 = m[19:16];
            ar = edge_ref(x0, y0, x1, y1, x2, y2);
            for (y = low(y0, y1, y2); y <= high(y0, y1, y2); y = y + 1)
                for (x = low(x0, x1, x2); x <= high(x0, x1, x2); x = x + 1) begin
                    w0 = edge_ref(x0, y0, x1, y1, x, y);
                    w1 = edge_ref(x1, y1, x2, y2, x, y);
                    w2 = edge_ref(x2, y2, x0, y0, x, y);
                    if ((ar > 0 && w0 >= 0 && w1 >= 0 && w2 >= 0) ||
                        (ar < 0 && w0 <= 0 && w1 <= 0 && w2 <= 0)) begin
                        v = blend_ref(m[15:8], ref_fb[y * 16 + x], m[7:0]);
                        ref_fb[y * 16 + x] = v;
                        expect_px[n_expect] = {y[3:0], x[3:0], v};
                        n_expect = n_expect + 1;
                    end
                end
        end
    endtask

    function [39:0] random_cmd(input integer dummy);
        reg [3:0] bx, by;
        reg [7:0] al;
        begin
            bx = $urandom(seed);
            by = $urandom(seed);
            al = solid ? 8'd255 : $urandom(seed);
            if (size >= 16)
                random_cmd = {$urandom(seed), 8'd0, al};
            else
                random_cmd = {bx, by, clip(bx, $urandom(seed)), clip(by, $urandom(seed)),
                              clip(bx, $urandom(seed)), clip(by, $urandom(seed)), 8'd0, al};
            random_cmd[15:8] = $urandom(seed);
        end
    endfunction

    function [3:0] clip(input [3:0] base, input integer r);
        integer v;
        begin
            v = base + (r & 32'h7fffffff) % (size + 1);
            clip = v > 15 ? 15 : v;
        end
    endfunction

    // Monitor: queue order, fairness, and every written pixel
    always @(posedge clk) if (!rst) begin
        if (take) begin
            if (take_cmd !== sent[take_id * 64 + n_seen[take_id]] || n_seen[take_id] >= n_sent[take_id])
                fail("QUEUE", take_id, n_seen[take_id], take_cmd[15:0]);
            n_seen[take_id] = n_seen[take_id] + 1;
            ref_tris = ref_tris + 1;
            draw_ref(take_cmd);
            for (k = 0; k < 4; k = k + 1)
                if (k == take_id || dut.empty[k]) waited[k] = 0;
                else begin
                    waited[k] = waited[k] + 1;
                    if (waited[k] == 4) fail("FAIR", k, 3, waited[k]);
                end
        end
        if (wb_valid) begin
            if (n_got >= n_expect)
                fail("EXTRA_PX", wb_addr, n_expect, n_got);
            else if (wb_addr !== expect_px[n_got][15:8])
                fail("COVER", n_got, expect_px[n_got][15:8], wb_addr);
            else if (wb_data !== expect_px[n_got][7:0])
                fail("COLOR", wb_addr, expect_px[n_got][7:0], wb_data);
            n_got = n_got + 1;
        end
    end

    // Time limit: a design that never goes idle is stopped and reported.
    initial begin
        #200000 fail("HANG", 0, 20000, 20000);
        $display("FAIL errors=%0d", errors);
        $finish;
    end

    initial begin
        if (!$value$plusargs("SEED=%d", seed)) seed = 1;
        if (!$value$plusargs("TEST=%s", test)) test = "random";
        errors = 0; n_expect = 0; n_got = 0; ref_tris = 0; quiet = 0;
        n_cmds = 40; gap = 6; size = 16; solid = 0;
        if (test == "small")   begin size = 2; n_cmds = 100; gap = 3; end
        if (test == "burst")   begin size = 5; n_cmds = 100; gap = 1; end
        if (test == "solid")   begin solid = 1; size = 8; end
        if (test == "slow")    begin size = 6; gap = 60; end
        if (test == "overlap") begin size = 1; n_cmds = 120; gap = 1; end
        for (i = 0; i < 4; i = i + 1) begin n_sent[i] = 0; n_seen[i] = 0; waited[i] = 0; end
        for (i = 0; i < 256; i = i + 1) ref_fb[i] = 0;
        if ($test$plusargs("WAVE")) begin
            $dumpfile("wave.vcd");
            $dumpvars(1, tb);
        end
        $display("INFO test=%0s seed=%0d", test, seed);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 0;

        while (n_cmds > 0) begin
            @(negedge clk);
            cmd_wr = 0;
            c = $urandom(seed) & 3;
            if (!cmd_full[c] && ($urandom(seed) & 32'h7fffffff) % gap == 0) begin
                sent[c * 64 + n_sent[c]] = random_cmd(0);
                if (n_sent[c] < 63) begin
                    cmd_data[c * 40 +: 40] = sent[c * 64 + n_sent[c]];
                    cmd_wr[c] = 1;
                    n_sent[c] = n_sent[c] + 1;
                end
                n_cmds = n_cmds - 1;
            end
        end
        @(negedge clk) cmd_wr = 0;

        i = 0;
        while (quiet < 8 && i < 60000) begin
            @(negedge clk);
            quiet = idle === 1'b1 ? quiet + 1 : 0;
            i = i + 1;
        end
        if (quiet < 8) fail("HANG", 0, 8, quiet);
        for (i = 0; i < 4; i = i + 1)
            if (n_seen[i] != n_sent[i]) fail("LOST_CMD", i, n_sent[i], n_seen[i]);
        if (n_got != n_expect) fail("PX_TOTAL", 0, n_expect, n_got);
        if (tri_count !== ref_tris[15:0]) fail("CNT_TRI", 0, ref_tris, tri_count);
        if (pix_count !== n_expect[15:0]) fail("CNT_PIX", 0, n_expect, pix_count);
        for (i = 0; i < 256; i = i + 1)
            if (dut.fb[i] !== ref_fb[i]) fail("FRAME", i, ref_fb[i], dut.fb[i]);
        if (errors == 0) $display("PASS triangles=%0d pixels=%0d", ref_tris, n_got);
        else             $display("FAIL errors=%0d", errors);
        $finish;
    end
endmodule
