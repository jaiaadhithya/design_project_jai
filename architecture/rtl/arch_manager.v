`timescale 1ns / 1ps
/* verilator lint_off BLKSEQ */
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
/* verilator lint_off INFINITELOOP */
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNUSEDPARAM */
// arch_manager.v — Runtime architecture + routing (structural plasticity)
// PRIMARY: conductance distribution from snn_core (G, G_io) drives topology/routes.
// SECONDARY: sensor statistics bias integration timesteps only (demo: LDR brightness).

module arch_manager #(
  parameter N_H    = 32,
  parameter N_OUT  = 4,
  parameter N_IN   = 4,
  parameter SRC_W  = 2,
  parameter MESH_ROWS = 4,
  parameter MESH_COLS = 8
)(
  input  wire        clk,
  input  wire        rst,
  input  wire        frame_valid,
  input  wire        train,
  input  wire [11:0] s0, s1, s2, s3,
  // Synaptic conductance snapshot (from snn_core, after prior-frame learning)
  input  wire [4:0]  cond_io_pot_cnt,
  input  wire [4:0]  cond_io_dorm_cnt,
  input  wire [7:0]  cond_io_avg,
  input  wire [35:0] cond_io_sensor_sum,
  input  wire [7:0]  cond_h_peak,
  input  wire [5:0]  cond_h_dorm_rows,
  input  wire [N_H*8-1:0]  cond_h_row_sum,
  input  wire [N_H*2-1:0]  cond_h_argmax_out,
  output reg  [5:0]  n_h1,
  output reg  [5:0]  n_h2,
  output reg  [4:0]  fanout,
  output reg  [5:0]  timesteps,
  output reg  [N_H*SRC_W-1:0] in_route,
  output reg  [N_H*5-1:0]     h1_src,
  output reg  [N_H*N_OUT-1:0] out_en,
  output reg  [N_H-1:0]       tile_active,
  output reg  [MESH_ROWS*(MESH_COLS-1)-1:0] mesh_h_link,
  output reg  [(MESH_ROWS-1)*MESH_COLS-1:0] mesh_v_link,
  output reg                  arch_updated
);

  localparam integer H_LINKS = MESH_ROWS * (MESH_COLS - 1);
  localparam integer V_LINKS = (MESH_ROWS - 1) * MESH_COLS;

  localparam integer H1_SRC_W = 5;

  function [5:0] clamp6;
    input [5:0] v;
    input [5:0] lo;
    input [5:0] hi;
    begin
      if (v < lo) clamp6 = lo;
      else if (v > hi) clamp6 = hi;
      else clamp6 = v;
    end
  endfunction

  function [4:0] clamp5;
    input [4:0] v;
    input [4:0] lo;
    input [4:0] hi;
    begin
      if (v < lo) clamp5 = lo;
      else if (v > hi) clamp5 = hi;
      else clamp5 = v;
    end
  endfunction

  wire [11:0] brightness = (s0 + s1 + s2 + s3) >> 2;

  wire [8:0] io_sum_s0 = cond_io_sensor_sum[8:0];
  wire [8:0] io_sum_s1 = cond_io_sensor_sum[17:9];
  wire [8:0] io_sum_s2 = cond_io_sensor_sum[26:18];
  wire [8:0] io_sum_s3 = cond_io_sensor_sum[35:27];

  reg [5:0] n_h1_n, n_h2_n;
  reg [4:0] fanout_n;
  reg [5:0] timesteps_n;

  integer idx;
  integer fo;
  integer hh;
  integer mr, mc, midx;
  reg [5:0] active_total6;
  wire [4:0] active_total5;
  reg [5:0] h1_r;
  reg [5:0] h2_r;
  reg [4:0] fan_r;
  reg [4:0] h1_src_val;
  reg [8:0] best_io_sum;
  reg [1:0] best_sensor;
  reg [7:0] best_h1_sum;
  reg [4:0] best_h1_idx;
  reg [7:0] cur_h_sum;
  reg [1:0] out_j_base;
  reg [2:0] route_sel;
  wire [4:0] h1_r5 = h1_r[4:0];
  wire [4:0] h2_r5 = h2_r[4:0];
  wire [4:0] h_total5 = h1_r5 + h2_r5;

  always @(posedge clk) begin
    if (rst) begin
      n_h1      <= 6'd16;
      n_h2      <= 6'd8;
      fanout    <= 5'd4;
      timesteps <= 6'd8;
      arch_updated <= 1'b0;
      h1_r = 6'd16;
      h2_r = 6'd8;
      fan_r = 5'd4;
      for (idx = 0; idx < N_H; idx = idx + 1) begin
        in_route[idx*SRC_W +: SRC_W] <= idx[SRC_W-1:0];
        h1_src[idx*H1_SRC_W +: H1_SRC_W] <= 5'd0;
        tile_active[idx] <= (idx < 24);
        for (fo = 0; fo < N_OUT; fo = fo + 1)
          out_en[idx*N_OUT + fo] <= 1'b0;
        if (idx < 24) begin
          for (fo = 0; fo < N_OUT; fo = fo + 1)
            if (fo < 4)
              out_en[idx*N_OUT + ((idx[1:0] + fo[1:0]) % N_OUT)] <= 1'b1;
        end
      end
      for (mr = 0; mr < MESH_ROWS; mr = mr + 1) begin
        for (mc = 0; mc < MESH_COLS - 1; mc = mc + 1) begin
          midx = mr * MESH_COLS + mc;
          mesh_h_link[mr*(MESH_COLS-1) + mc] <=
            tile_active[midx] & tile_active[midx + 1];
        end
        if (mr < MESH_ROWS - 1)
          for (mc = 0; mc < MESH_COLS; mc = mc + 1) begin
            midx = mr * MESH_COLS + mc;
            mesh_v_link[mr*MESH_COLS + mc] <=
              tile_active[midx] & tile_active[midx + MESH_COLS];
          end
      end
    end else begin
      arch_updated <= 1'b0;
      if (frame_valid && train) begin
        n_h1_n      = n_h1;
        n_h2_n      = n_h2;
        fanout_n    = fanout;
        timesteps_n = timesteps;

        // --- Structural plasticity from conductance (primary) ---
        // Dormant sensor pathways -> shrink active H1 pool
        if (cond_io_dorm_cnt >= 5'd10)
          n_h1_n = clamp6(n_h1 - 6'd2, 6'd4, 6'd32);
        else if (cond_io_pot_cnt >= 5'd4)
          n_h1_n = clamp6(n_h1 + 6'd2, 6'd4, 6'd32);

        // Dormant hidden rows -> reduce H2; potentiated hidden peak -> grow H2
        if (cond_h_dorm_rows >= 6'd24 && n_h2 > 6'd0)
          n_h2_n = clamp6(n_h2 - 6'd1, 6'd0, 6'd32);
        else if (cond_h_peak >= 8'd80)
          n_h2_n = clamp6(n_h2 + 6'd1, 6'd0, 6'd32);

        // Potentiated direct sensor->output paths -> increase fanout
        if (cond_io_pot_cnt >= 5'd3)
          fanout_n = clamp5(fanout + 5'd1, 5'd1, 5'd16);
        else if (cond_io_dorm_cnt >= 5'd12)
          fanout_n = clamp5(fanout - 5'd1, 5'd1, 5'd16);

        // Active conductance mass -> deeper per-frame integration
        if (cond_io_avg >= 8'd70)
          timesteps_n = clamp6(timesteps + 6'd1, 6'd2, 6'd32);
        else if (cond_io_avg <= 8'd20)
          timesteps_n = clamp6(timesteps - 6'd1, 6'd2, 6'd32);

        // --- Sensor bias (secondary): timesteps only in demo ---
        if (brightness > 12'd760)
          timesteps_n = clamp6(timesteps_n + 6'd1, 6'd2, 6'd32);
        else if (brightness < 12'd260)
          timesteps_n = clamp6(timesteps_n - 6'd1, 6'd2, 6'd32);

        if ((n_h1_n + n_h2_n) > N_H)
          n_h2_n = N_H - n_h1_n;

        n_h1      <= n_h1_n;
        n_h2      <= n_h2_n;
        fanout    <= fanout_n;
        timesteps <= timesteps_n;
        h1_r = n_h1_n;
        h2_r = n_h2_n;
        fan_r = fanout_n;

        active_total6 = n_h1_n + n_h2_n;
        active_total5 = active_total6[4:0];

        for (idx = 0; idx < N_H; idx = idx + 1)
          tile_active[idx] <= (idx[4:0] < active_total5);

        for (mr = 0; mr < MESH_ROWS; mr = mr + 1) begin
          for (mc = 0; mc < MESH_COLS - 1; mc = mc + 1) begin
            midx = mr * MESH_COLS + mc;
            mesh_h_link[mr*(MESH_COLS-1) + mc] <=
              (midx < active_total6) & ((midx + 1) < active_total6);
            if (cond_io_dorm_cnt >= 5'd8 && (mc == 0 || mc == MESH_COLS - 2))
              mesh_h_link[mr*(MESH_COLS-1) + mc] <= 1'b0;
            if (cond_io_pot_cnt >= 5'd4 &&
                (midx < active_total6) && ((midx + 1) < active_total6))
              mesh_h_link[mr*(MESH_COLS-1) + mc] <= 1'b1;
          end
          if (mr < MESH_ROWS - 1)
            for (mc = 0; mc < MESH_COLS; mc = mc + 1) begin
              midx = mr * MESH_COLS + mc;
              mesh_v_link[mr*MESH_COLS + mc] <=
                (midx < active_total6) & ((midx + MESH_COLS) < active_total6);
              if (cond_h_dorm_rows >= 6'd20 && mr == 0)
                mesh_v_link[mr*MESH_COLS + mc] <= 1'b0;
              if (cond_h_peak >= 8'd80 &&
                  (midx < active_total6) && ((midx + MESH_COLS) < active_total6))
                mesh_v_link[mr*MESH_COLS + mc] <= 1'b1;
            end
        end

        for (idx = 0; idx < N_H; idx = idx + 1) begin
          // Sensor border R-tiles (row 0 columns): route strongest sensor per column
          if (idx < MESH_COLS && idx < h1_r5) begin
            best_io_sum = io_sum_s0;
            best_sensor = 2'd0;
            if (io_sum_s1 > best_io_sum) begin
              best_io_sum = io_sum_s1;
              best_sensor = 2'd1;
            end
            if (io_sum_s2 > best_io_sum) begin
              best_io_sum = io_sum_s2;
              best_sensor = 2'd2;
            end
            if (io_sum_s3 > best_io_sum) begin
              best_io_sum = io_sum_s3;
              best_sensor = 2'd3;
            end
            route_sel = {1'b0, best_sensor} + {1'b0, idx[1:0]};
            in_route[idx*SRC_W +: SRC_W] <= route_sel[1:0];
          end else if (idx < MESH_COLS) begin
            in_route[idx*SRC_W +: SRC_W] <= idx[SRC_W-1:0];
          end

          // Inter-tile connectivity is physical mesh links (mesh_h/v_link), not h1_src map
          h1_src[idx*H1_SRC_W +: H1_SRC_W] <= 5'd0;

          // Fanout mask: anchor outputs at conductance argmax per hidden row
          for (fo = 0; fo < N_OUT; fo = fo + 1)
            out_en[idx*N_OUT + fo] <= 1'b0;
          if (idx < h_total5 && (fan_r != 0)) begin
            out_j_base = cond_h_argmax_out[idx*2 +: 2];
            for (fo = 0; fo < N_OUT; fo = fo + 1) begin
              if (fo < fan_r)
                out_en[idx*N_OUT + ((out_j_base + fo[1:0]) % N_OUT)] <= 1'b1;
            end
          end
        end
        arch_updated <= 1'b1;
      end
    end
  end

endmodule
