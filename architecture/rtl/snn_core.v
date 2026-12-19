`timescale 1ns / 1ps
/* verilator lint_off BLKSEQ */
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNUSEDPARAM */
// snn_core.v — LIF + memristor crossbars on a 2D Mosaic mesh (N-tiles + R-tiles)
// Hidden: mosaic_mesh (4x8 neuron tiles, inter-tile routing_tile_link on edges)
// Output: hidden 32x4 column current -> LIF + WTA
// The sensor 4x4 is still trained, but its current does not reach the output LIF.
// arch_manager: tile_active, mesh_h/v_link, in_route (sensor border), out_en

module snn_core #(
  parameter N_IN   = 4,
  parameter N_H    = 32,
  parameter N_OUT  = 4,
  parameter SRC_W  = 2,
  parameter MESH_ROWS = 4,
  parameter MESH_COLS = 8,
  parameter V_THRESH_H   = 12'd120,
  parameter V_THRESH_O   = 16'd200,
  parameter LEAK_H       = 12'd5,
  parameter LEAK_O       = 16'd5,
  parameter INPUT_SHIFT  = 2,
  parameter NOISE_MARGIN = 10'd20,
  parameter G_MIN   = 8'd1,
  parameter G_MAX   = 8'd250,
  parameter G_INIT  = 8'd10,
  parameter D_POT   = 8'd32,
  parameter D_DEP   = 8'd8,
  parameter IO_MUL_SHIFT = 4'd9,
  parameter H_TO_O_SHIFT = 4'd4,
  parameter REF_H_FRAMES = 4'd2,
  parameter REF_O_FRAMES = 4'd2,
  parameter WTA_HYST     = 16'd16,
  parameter INHIB_O      = 16'd24,
  parameter TRAIN_MIN_CUR = 12'd12
)(
  input  wire clk,
  input  wire rst,
  input  wire frame_valid,
  input  wire [11:0] s0, s1, s2, s3,
  input  wire [7:0]  btn_mask,
  input  wire [5:0] cfg_n_h1,
  input  wire [5:0] cfg_n_h2,
  input  wire [4:0] cfg_fanout,
  input  wire [5:0] cfg_timesteps,
  input  wire [N_H*SRC_W-1:0] cfg_in_route,
  input  wire [N_H*5-1:0]       cfg_h1_src,
  input  wire [N_H-1:0]         cfg_tile_active,
  input  wire [MESH_ROWS*(MESH_COLS-1)-1:0] cfg_mesh_h_link,
  input  wire [(MESH_ROWS-1)*MESH_COLS-1:0] cfg_mesh_v_link,
  input  wire [N_H*N_OUT-1:0]   cfg_out_en,
  output reg  frame_done,
  output reg [3:0] dir_bits,
  output reg [N_H-1:0] h_spike,
  output wire [N_H*8-1:0] monitor_v_h,
  output wire [15:0] v_o0, v_o1, v_o2, v_o3,
  output reg  [4:0]  cond_io_pot_cnt,
  output reg  [4:0]  cond_io_dorm_cnt,
  output reg  [7:0]  cond_io_avg,
  output reg  [35:0] cond_io_sensor_sum,
  output reg  [7:0]  cond_h_peak,
  output reg  [5:0]  cond_h_dorm_rows,
  output reg  [N_H*8-1:0] cond_h_row_sum,
  output reg  [N_H*2-1:0] cond_h_argmax_out
);

  localparam COND_POT_THRESH     = 8'd200;
  localparam COND_DORMANT_THRESH = 8'd16;
  localparam CONTRIB_W           = 20;

  reg [15:0] v_mem_o [0:N_OUT-1];
  reg [3:0]  ref_o   [0:N_OUT-1];

  reg        baseline_valid;
  reg [9:0]  baseline [0:3];

  assign v_o0 = v_mem_o[0];
  assign v_o1 = v_mem_o[1];
  assign v_o2 = v_mem_o[2];
  assign v_o3 = v_mem_o[3];

  wire [11:0] sensor [0:3];
  assign sensor[0] = s0;
  assign sensor[1] = s1;
  assign sensor[2] = s2;
  assign sensor[3] = s3;

  wire [9:0] s0_10 = sensor[0][9:0];
  wire [9:0] s1_10 = sensor[1][9:0];
  wire [9:0] s2_10 = sensor[2][9:0];
  wire [9:0] s3_10 = sensor[3][9:0];

  wire [9:0] diff0_10 = baseline_valid ?
    (s0_10 > baseline[0] ? (s0_10 - baseline[0]) : (baseline[0] - s0_10)) : 10'd0;
  wire [9:0] diff1_10 = baseline_valid ?
    (s1_10 > baseline[1] ? (s1_10 - baseline[1]) : (baseline[1] - s1_10)) : 10'd0;
  wire [9:0] diff2_10 = baseline_valid ?
    (s2_10 > baseline[2] ? (s2_10 - baseline[2]) : (baseline[2] - s2_10)) : 10'd0;
  wire [9:0] diff3_10 = baseline_valid ?
    (s3_10 > baseline[3] ? (s3_10 - baseline[3]) : (baseline[3] - s3_10)) : 10'd0;

  wire [11:0] current [0:3];
  assign current[0] = (diff0_10 > NOISE_MARGIN) ? ({2'b00, diff0_10} >> INPUT_SHIFT) : 12'd0;
  assign current[1] = (diff1_10 > NOISE_MARGIN) ? ({2'b00, diff1_10} >> INPUT_SHIFT) : 12'd0;
  assign current[2] = (diff2_10 > NOISE_MARGIN) ? ({2'b00, diff2_10} >> INPUT_SHIFT) : 12'd0;
  assign current[3] = (diff3_10 > NOISE_MARGIN) ? ({2'b00, diff3_10} >> INPUT_SHIFT) : 12'd0;

  wire train = btn_mask[0];
  wire left  = btn_mask[1];
  wire right = btn_mask[2];
  wire front = btn_mask[3];
  wire back  = btn_mask[4];

  wire last_step = ts_active && ((ts_idx + 6'd1) >= cfg_timesteps);
  wire [11:0] peak_01 = (current[0] > current[1]) ? current[0] : current[1];
  wire [11:0] peak_23 = (current[2] > current[3]) ? current[2] : current[3];
  wire [11:0] peak_cur = (peak_01 > peak_23) ? peak_01 : peak_23;
  wire level_ok = (peak_cur >= TRAIN_MIN_CUR);
  wire [3:0] col_wr;

  dir_col_write COL_WR (
    .front(front),
    .back(back),
    .left(left),
    .right(right),
    .train(train),
    .allow(last_step & level_ok),
    .col_wr(col_wr)
  );

  reg [5:0] ts_idx;
  reg       ts_active;
  wire      mesh_integrate = ts_active;
  wire [N_H-1:0] mesh_spike;

  mosaic_mesh #(
    .N_IN(N_IN),
    .MESH_ROWS(MESH_ROWS),
    .MESH_COLS(MESH_COLS),
    .N_H(N_H),
    .SRC_W(SRC_W),
    .V_THRESH_H(V_THRESH_H),
    .LEAK_H(LEAK_H),
    .REF_H_FRAMES(REF_H_FRAMES)
  ) HIDDEN_MESH (
    .clk(clk),
    .rst(rst),
    .integrate_en(mesh_integrate),
    .sensor_cur0(current[0]),
    .sensor_cur1(current[1]),
    .sensor_cur2(current[2]),
    .sensor_cur3(current[3]),
    .cfg_in_route(cfg_in_route),
    .cfg_tile_active(cfg_tile_active),
    .cfg_mesh_h_link(cfg_mesh_h_link),
    .cfg_mesh_v_link(cfg_mesh_v_link),
    .tile_spike(mesh_spike),
    .monitor_v_h(monitor_v_h)
  );

  // --- Memristor crossbars (sensor -> output, hidden -> output) ---
  wire [N_IN-1:0] io_row_active;
  wire [N_IN*12-1:0] io_row_val;
  wire [N_IN*N_OUT-1:0] io_cell_en;
  wire [N_OUT*CONTRIB_W-1:0] io_col_current;
  wire [N_IN*N_OUT*8-1:0] g_io_flat;

  assign io_row_active[0] = |current[0];
  assign io_row_active[1] = |current[1];
  assign io_row_active[2] = |current[2];
  assign io_row_active[3] = |current[3];
  assign io_row_val[0*12 +: 12] = current[0];
  assign io_row_val[1*12 +: 12] = current[1];
  assign io_row_val[2*12 +: 12] = current[2];
  assign io_row_val[3*12 +: 12] = current[3];
  assign io_cell_en = {N_IN*N_OUT{1'b1}};

  reg [N_H-1:0] h_spike_next;
  reg [N_OUT-1:0]  train_col_oh;
  reg [N_IN*8-1:0] train_io_g;

  wire [N_H-1:0] ho_row_active = h_spike_next;
  wire [N_H*12-1:0] ho_row_val = {N_H*12{1'b0}};
  wire [N_OUT*CONTRIB_W-1:0] ho_col_current;
  wire [N_H*N_OUT*8-1:0] g_ho_flat;

  crossbar #(
    .N_ROWS(N_IN),
    .N_COLS(N_OUT),
    .ROW_VAL_W(12),
    .G_MIN(G_MIN),
    .G_MAX(G_MAX),
    .G_INIT(G_INIT),
    .D_POT(D_POT),
    .D_DEP(D_DEP),
    .MUL_SHIFT(IO_MUL_SHIFT),
    .SPIKE_SHIFT(H_TO_O_SHIFT),
    .ROW_MODE(0)
  ) XBAR_IO (
    .clk(clk),
    .rst(rst),
    .row_active(io_row_active),
    .row_val(io_row_val),
    .cell_en(io_cell_en),
    .col_wr(train_col_oh),
    .train_g(train_io_g),
    .global_pot_en(1'b0),
    .global_dep_en(1'b0),
    .col_current(io_col_current),
    .g_flat(g_io_flat)
  );

  crossbar #(
    .N_ROWS(N_H),
    .N_COLS(N_OUT),
    .ROW_VAL_W(12),
    .G_MIN(G_MIN),
    .G_MAX(G_MAX),
    .G_INIT(G_INIT),
    .D_POT(D_POT),
    .D_DEP(D_DEP),
    .MUL_SHIFT(IO_MUL_SHIFT),
    .SPIKE_SHIFT(H_TO_O_SHIFT),
    .ROW_MODE(1)
  ) XBAR_HO (
    .clk(clk),
    .rst(rst),
    .row_active(ho_row_active),
    .row_val(ho_row_val),
    .cell_en(cfg_out_en),
    .col_wr({N_OUT{1'b0}}),
    .train_g({N_H*8{1'b0}}),
    .global_pot_en(1'b0),
    .global_dep_en(1'b0),
    .col_current(ho_col_current),
    .g_flat(g_ho_flat)
  );

  integer i, j;
  reg [3:0]     o_spike_next;
  reg [15:0]    v_o_tmp;
  reg [15:0]    v_o_next [0:N_OUT-1];
  reg [15:0]    max_val;
  reg [1:0]     max_idx;
  reg [1:0]     sel_idx;
  reg [15:0]    cur_val;
  reg [1:0]     winner_idx;
  integer       s;
  reg [CONTRIB_W-1:0] syn_current_j;

  // Eight bins of each sensor against the strongest sensor in this frame.
  // The top bin is G_MAX. The bottom bin is G_MIN. The other six sit evenly between.
  function [7:0] rel_g;
    input [11:0] c;
    input [11:0] mx;
    reg [14:0] scaled;
    reg [2:0]  level;
    begin
      scaled = {c, 3'b000};
      if (c >= mx)
        level = 3'd7;
      else if (scaled >= (mx * 12'd7))
        level = 3'd7;
      else if (scaled >= (mx * 12'd6))
        level = 3'd6;
      else if (scaled >= (mx * 12'd5))
        level = 3'd5;
      else if (scaled >= (mx * 12'd4))
        level = 3'd4;
      else if (scaled >= (mx * 12'd3))
        level = 3'd3;
      else if (scaled >= (mx * 12'd2))
        level = 3'd2;
      else if (scaled >= mx)
        level = 3'd1;
      else
        level = 3'd0;

      if (level == 3'd7)
        rel_g = G_MAX;
      else
        rel_g = G_MIN + (level * ((G_MAX - G_MIN) / 8'd7));
    end
  endfunction

  always @(posedge clk) begin
    if (rst) begin
      ts_active <= 1'b0;
      ts_idx    <= 6'd0;
      frame_done <= 1'b0;
    end else begin
      frame_done <= 1'b0;
      if (frame_valid && baseline_valid && !ts_active) begin
        ts_active <= 1'b1;
        ts_idx    <= 6'd0;
      end else if (ts_active) begin
        if (ts_idx + 6'd1 >= cfg_timesteps) begin
          ts_active  <= 1'b0;
          ts_idx     <= 6'd0;
          frame_done <= 1'b1;
        end else begin
          ts_idx <= ts_idx + 6'd1;
        end
      end
    end
  end

  always @(posedge clk) begin
    if (rst) begin
      dir_bits <= 4'b0000;
      h_spike  <= {N_H{1'b0}};
      h_spike_next <= {N_H{1'b0}};
      baseline_valid <= 1'b0;
      winner_idx <= 2'd0;
      train_col_oh <= {N_OUT{1'b0}};
      train_io_g   <= {N_IN*8{1'b0}};
      for (j = 0; j < N_OUT; j = j + 1) begin
        v_mem_o[j] <= 16'd0;
        ref_o[j]   <= 4'd0;
      end
      for (i = 0; i < 4; i = i + 1)
        baseline[i] <= 10'd0;
    end else begin
      train_col_oh <= col_wr;
      if (col_wr != {N_OUT{1'b0}}) begin
        for (s = 0; s < N_IN; s = s + 1)
          train_io_g[s*8 +: 8] <= rel_g(current[s], peak_cur);
      end

      if (frame_valid && !baseline_valid) begin
        baseline[0] <= s0_10;
        baseline[1] <= s1_10;
        baseline[2] <= s2_10;
        baseline[3] <= s3_10;
        baseline_valid <= 1'b1;
        h_spike  <= {N_H{1'b0}};
        h_spike_next <= {N_H{1'b0}};
        dir_bits <= 4'b0000;
      end else if (ts_active) begin
        h_spike_next = mesh_spike;
        h_spike <= h_spike_next;

        o_spike_next = 4'b0000;
        for (j = 0; j < N_OUT; j = j + 1) begin
          if (ref_o[j] != 0) begin
            ref_o[j] <= ref_o[j] - 4'd1;
            v_o_next[j] = 16'd0;
          end else begin
            syn_current_j = ho_col_current[j*CONTRIB_W +: CONTRIB_W];

            if (v_mem_o[j] > LEAK_O)
              v_o_tmp = (v_mem_o[j] - LEAK_O) + syn_current_j[15:0];
            else
              v_o_tmp = syn_current_j[15:0];

            if (v_o_tmp > 16'd255)
              v_o_tmp = 16'd255;
            v_o_next[j] = v_o_tmp;
          end
        end

        max_idx = 2'd0;
        max_val = v_o_next[0];
        for (j = 1; j < N_OUT; j = j + 1) begin
          if (v_o_next[j] > max_val) begin
            max_val = v_o_next[j];
            max_idx = j[1:0];
          end
        end

        cur_val = v_o_next[winner_idx];
        if (cur_val + WTA_HYST >= max_val)
          sel_idx = winner_idx;
        else
          sel_idx = max_idx;
        winner_idx <= sel_idx;

        for (j = 0; j < N_OUT; j = j + 1) begin
          if (j[1:0] == sel_idx && v_o_next[j] >= V_THRESH_O) begin
            o_spike_next[j] = 1'b1;
            v_mem_o[j] <= 16'd0;
            ref_o[j] <= REF_O_FRAMES;
          end else begin
            o_spike_next[j] = 1'b0;
            if (j[1:0] == sel_idx)
              v_mem_o[j] <= v_o_next[j];
            else begin
              if (v_o_next[j] > INHIB_O)
                v_mem_o[j] <= v_o_next[j] - INHIB_O;
              else
                v_mem_o[j] <= 16'd0;
            end
          end
        end

        if (last_step)
          dir_bits <= o_spike_next;
      end
    end
  end

  // --- Conductance statistics from crossbar g_flat ---
  integer si, sj, sk;
  reg [4:0] pot_cnt_r;
  reg [4:0] dorm_cnt_r;
  reg [11:0] io_sum_all_r;
  reg [8:0] sensor_sum_r [0:3];
  reg [7:0] row_sum_r [0:N_H-1];
  reg [7:0] row_max_r;
  reg [5:0] h_dorm_rows_r;
  reg [1:0] argmax_j_r [0:N_H-1];
  reg [7:0] g_cell;

  always @(*) begin
    pot_cnt_r = 5'd0;
    dorm_cnt_r = 5'd0;
    io_sum_all_r = 12'd0;
    sensor_sum_r[0] = 9'd0;
    sensor_sum_r[1] = 9'd0;
    sensor_sum_r[2] = 9'd0;
    sensor_sum_r[3] = 9'd0;
    h_dorm_rows_r = 6'd0;
    cond_h_peak = 8'd0;

    for (si = 0; si < N_IN; si = si + 1) begin
      for (sj = 0; sj < N_OUT; sj = sj + 1) begin
        g_cell = g_io_flat[(si * N_OUT + sj) * 8 +: 8];
        io_sum_all_r = io_sum_all_r + g_cell;
        sensor_sum_r[si] = sensor_sum_r[si] + g_cell;
        if (g_cell >= COND_POT_THRESH)
          pot_cnt_r = pot_cnt_r + 5'd1;
        if (g_cell <= COND_DORMANT_THRESH)
          dorm_cnt_r = dorm_cnt_r + 5'd1;
      end
    end

    cond_io_pot_cnt = pot_cnt_r;
    cond_io_dorm_cnt = dorm_cnt_r;
    cond_io_avg = io_sum_all_r[11:4];
    cond_io_sensor_sum = {
      sensor_sum_r[3][8:0], sensor_sum_r[2][8:0],
      sensor_sum_r[1][8:0], sensor_sum_r[0][8:0]
    };

    for (sk = 0; sk < N_H; sk = sk + 1) begin
      row_sum_r[sk] = 8'd0;
      argmax_j_r[sk] = 2'd0;
      row_max_r = 8'd0;
      for (sj = 0; sj < N_OUT; sj = sj + 1) begin
        g_cell = g_ho_flat[(sk * N_OUT + sj) * 8 +: 8];
        row_sum_r[sk] = row_sum_r[sk] + g_cell;
        if (g_cell > row_max_r) begin
          row_max_r = g_cell;
          argmax_j_r[sk] = sj[1:0];
        end
      end
      cond_h_row_sum[sk*8 +: 8] = row_sum_r[sk];
      cond_h_argmax_out[sk*2 +: 2] = argmax_j_r[sk];
      if (row_max_r > cond_h_peak)
        cond_h_peak = row_max_r;
      if (row_max_r <= COND_DORMANT_THRESH)
        h_dorm_rows_r = h_dorm_rows_r + 6'd1;
    end
    cond_h_dorm_rows = h_dorm_rows_r;
  end

endmodule
