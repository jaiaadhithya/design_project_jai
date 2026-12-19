`timescale 1ns / 1ps
/* verilator lint_off BLKSEQ */
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
/* verilator lint_off UNUSEDSIGNAL */
// mosaic_mesh.v — 2D Mosaic: N-tiles at nodes, R-tiles on edges (N/S/E/W)
//   [N]--R--[N]--R--[N]
//    |       |       |
//    R       R       R
//    |       |       |
//   [N]--R--[N] ...

module mosaic_mesh #(
  parameter N_IN       = 4,
  parameter MESH_ROWS  = 4,
  parameter MESH_COLS  = 8,
  parameter N_H          = MESH_ROWS * MESH_COLS,
  parameter SRC_W        = 2,
  parameter VAL_W        = 12,
  parameter V_THRESH_H   = 12'd120,
  parameter LEAK_H       = 12'd5,
  parameter REF_H_FRAMES = 4'd2
)(
  input  wire clk,
  input  wire rst,
  input  wire integrate_en,
  input  wire [11:0] sensor_cur0,
  input  wire [11:0] sensor_cur1,
  input  wire [11:0] sensor_cur2,
  input  wire [11:0] sensor_cur3,
  input  wire [N_H*SRC_W-1:0]     cfg_in_route,
  input  wire [N_H-1:0]           cfg_tile_active,
  input  wire [MESH_ROWS*(MESH_COLS-1)-1:0] cfg_mesh_h_link,
  input  wire [(MESH_ROWS-1)*MESH_COLS-1:0] cfg_mesh_v_link,
  output wire [N_H-1:0]           tile_spike,
  output wire [N_H*8-1:0]         monitor_v_h
);

  wire [VAL_W-1:0] sensor_bus [0:N_IN-1];
  assign sensor_bus[0] = sensor_cur0;
  assign sensor_bus[1] = sensor_cur1;
  assign sensor_bus[2] = sensor_cur2;
  assign sensor_bus[3] = sensor_cur3;

  wire [VAL_W-1:0] inj_sensor [0:MESH_COLS-1];
  genvar gc;
  generate
    for (gc = 0; gc < MESH_COLS; gc = gc + 1) begin : SENSOR_INJ
      assign inj_sensor[gc] = cfg_tile_active[gc] ?
          sensor_bus[cfg_in_route[gc*SRC_W +: SRC_W]] : {VAL_W{1'b0}};
    end
  endgenerate

  wire [VAL_W-1:0] link_cur_e [0:MESH_ROWS-1][0:MESH_COLS-1];
  wire [VAL_W-1:0] link_cur_w [0:MESH_ROWS-1][0:MESH_COLS-1];
  wire [VAL_W-1:0] link_cur_n [0:MESH_ROWS-1][0:MESH_COLS-1];
  wire [VAL_W-1:0] link_cur_s [0:MESH_ROWS-1][0:MESH_COLS-1];

  wire [MESH_ROWS-1:0][MESH_COLS-1:0] nt_spike;
  wire [MESH_ROWS-1:0][MESH_COLS-1:0] nt_active;
  reg  [MESH_ROWS-1:0][MESH_COLS-1:0] spike_lat;

  integer rli, cli;
  always @(posedge clk) begin
    if (rst) begin
      for (rli = 0; rli < MESH_ROWS; rli = rli + 1)
        for (cli = 0; cli < MESH_COLS; cli = cli + 1)
          spike_lat[rli][cli] <= 1'b0;
    end else if (integrate_en) begin
      for (rli = 0; rli < MESH_ROWS; rli = rli + 1)
        for (cli = 0; cli < MESH_COLS; cli = cli + 1)
          spike_lat[rli][cli] <= nt_spike[rli][cli];
    end
  end

  wire [MESH_ROWS-1:0][MESH_COLS-1:0] link_spike;
  generate
    genvar gr, gc2, gh, gv;
    for (gr = 0; gr < MESH_ROWS; gr = gr + 1) begin : ROW
      for (gc2 = 0; gc2 < MESH_COLS; gc2 = gc2 + 1) begin : COL
        assign nt_active[gr][gc2] = cfg_tile_active[gr*MESH_COLS + gc2];
        assign link_spike[gr][gc2] = integrate_en ? spike_lat[gr][gc2] : 1'b0;

        if (gc2 < MESH_COLS - 1) begin : HLINK
          routing_tile_link #(.VAL_W(VAL_W)) H_FWD (
            .spike_in(link_spike[gr][gc2]),
            .link_en(cfg_mesh_h_link[gr*(MESH_COLS-1) + gc2]),
            .current_out(link_cur_e[gr][gc2+1])
          );
          routing_tile_link #(.VAL_W(VAL_W)) H_REV (
            .spike_in(link_spike[gr][gc2+1]),
            .link_en(cfg_mesh_h_link[gr*(MESH_COLS-1) + gc2]),
            .current_out(link_cur_w[gr][gc2])
          );
        end else begin
          assign link_cur_e[gr][gc2] = {VAL_W{1'b0}};
        end

        if (gr < MESH_ROWS - 1) begin : VLINK
          routing_tile_link #(.VAL_W(VAL_W)) V_FWD (
            .spike_in(link_spike[gr][gc2]),
            .link_en(cfg_mesh_v_link[gr*MESH_COLS + gc2]),
            .current_out(link_cur_s[gr+1][gc2])
          );
          routing_tile_link #(.VAL_W(VAL_W)) V_REV (
            .spike_in(link_spike[gr+1][gc2]),
            .link_en(cfg_mesh_v_link[gr*MESH_COLS + gc2]),
            .current_out(link_cur_n[gr][gc2])
          );
        end else begin
          assign link_cur_n[gr][gc2] = {VAL_W{1'b0}};
        end

        if (gc2 == 0)
          assign link_cur_w[gr][gc2] = {VAL_W{1'b0}};
        if (gr == 0)
          assign link_cur_n[gr][gc2] = {VAL_W{1'b0}};
        if (gr == 0)
          assign link_cur_s[gr][gc2] = {VAL_W{1'b0}};
        if (gr == MESH_ROWS - 1)
          assign link_cur_s[gr][gc2] = {VAL_W{1'b0}};

        wire [VAL_W-1:0] nt_v_mem;
        neuron_tile #(
          .VAL_W(VAL_W),
          .V_THRESH(V_THRESH_H),
          .LEAK(LEAK_H),
          .REF_FRAMES(REF_H_FRAMES)
        ) NT (
          .clk(clk),
          .rst(rst),
          .active(nt_active[gr][gc2]),
          .integrate_en(integrate_en),
          .in_n(link_cur_n[gr][gc2]),
          .in_s(link_cur_s[gr][gc2]),
          .in_e(link_cur_e[gr][gc2]),
          .in_w(link_cur_w[gr][gc2]),
          .in_sensor((gr == 0) ? inj_sensor[gc2] : {VAL_W{1'b0}}),
          .spike_out(nt_spike[gr][gc2]),
          .v_mem(nt_v_mem),
          .ref_cnt()
        );
        assign monitor_v_h[(gr*MESH_COLS+gc2)*8 +: 8] = nt_v_mem[11:4];
      end
    end
  endgenerate

  genvar gi;
  generate
    for (gi = 0; gi < N_H; gi = gi + 1) begin : SPIKE_MAP
      assign tile_spike[gi] = nt_spike[gi / MESH_COLS][gi % MESH_COLS];
    end
  endgenerate

endmodule
