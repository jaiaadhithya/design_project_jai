`timescale 1ns / 1ps
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
/* verilator lint_off UNUSEDSIGNAL */
// crossbar.v — N_ROWS x N_COLS VTEAM memristor crossbar with column-parallel MAC
// Each crossing is one memristor_cell (1T1R, VTEAM digital emulator).
// Column wires sum cell currents.
// ROW_MODE_GRADED: I_cell = (row_val * g) >> MUL_SHIFT  (sensor currents)
// ROW_MODE_SPIKE:  I_cell = (g >> SPIKE_SHIFT) when row spikes (hidden path)

module crossbar #(
  parameter integer N_ROWS      = 4,
  parameter integer N_COLS        = 4,
  parameter integer ROW_VAL_W    = 12,
  parameter integer G_WIDTH      = 8,
  parameter integer N_STATES     = 256,
  parameter integer CONTRIB_W     = 20,
  parameter [G_WIDTH-1:0] G_MIN   = 8'd1,
  parameter [G_WIDTH-1:0] G_MAX   = 8'd250,
  parameter [G_WIDTH-1:0] G_INIT  = 8'd10,
  parameter [7:0] D_POT          = 8'd32,
  parameter [7:0] D_DEP          = 8'd8,
  parameter integer MUL_SHIFT    = 9,
  parameter integer SPIKE_SHIFT  = 4,
  parameter        ROW_MODE_GRADED = 0,
  parameter        ROW_MODE_SPIKE  = 1,
  parameter integer ROW_MODE     = ROW_MODE_GRADED
)(
  input  wire                           clk,
  input  wire                           rst,
  input  wire [N_ROWS-1:0]              row_active,
  input  wire [N_ROWS*ROW_VAL_W-1:0]    row_val,
  input  wire [N_ROWS*N_COLS-1:0]       cell_en,
  // One-hot column overwrite. A set bit loads train_g into every row of that column.
  input  wire [N_COLS-1:0]              col_wr,
  input  wire [N_ROWS*G_WIDTH-1:0]      train_g,
  // Optional per-cell potentiate/depress (STDP-style; unused when train_en uses set)
  input  wire                           global_pot_en,
  input  wire                           global_dep_en,
  output wire [N_COLS*CONTRIB_W-1:0]    col_current,
  output wire [N_ROWS*N_COLS*G_WIDTH-1:0] g_flat
);

  wire [G_WIDTH-1:0] g_rc [0:N_ROWS-1][0:N_COLS-1];
  wire [CONTRIB_W-1:0] i_rc [0:N_ROWS-1][0:N_COLS-1];

  genvar gr, gc;
  generate
    for (gr = 0; gr < N_ROWS; gr = gr + 1) begin : GEN_ROW
      wire [ROW_VAL_W-1:0] rv = row_val[gr*ROW_VAL_W +: ROW_VAL_W];
      wire row_on = row_active[gr];

      for (gc = 0; gc < N_COLS; gc = gc + 1) begin : GEN_COL
        localparam integer FLAT = gr * N_COLS + gc;
        wire cell_on = cell_en[FLAT];
        wire mac_active = row_on && cell_on;

        wire pot_en = global_pot_en && cell_on;
        wire dep_en = global_dep_en && cell_on && !global_pot_en;
        wire set_en = col_wr[gc] && !global_pot_en && !global_dep_en;
        wire [G_WIDTH-1:0] set_val = train_g[gr*G_WIDTH +: G_WIDTH];
        wire [7:0] step_val = dep_en ? D_DEP : D_POT;

        memristor_cell #(
          .N_STATES(N_STATES),
          .G_WIDTH(G_WIDTH),
          .G_MIN(G_MIN),
          .G_MAX(G_MAX),
          .G_INIT(G_INIT)
        ) CELL (
          .clk(clk),
          .rst(rst),
          .potentiate_en(pot_en),
          .depress_en(dep_en),
          .steps(step_val),
          .set_en(set_en),
          .set_g_val(set_val),
          .g_out(g_rc[gr][gc])
        );

        assign g_flat[FLAT*G_WIDTH +: G_WIDTH] = g_rc[gr][gc];

        if (ROW_MODE == ROW_MODE_GRADED) begin : MAC_GRADED
          wire [19:0] prod = rv * g_rc[gr][gc];
          assign i_rc[gr][gc] = mac_active ? (prod >> MUL_SHIFT) : {CONTRIB_W{1'b0}};
        end else begin : MAC_SPIKE
          assign i_rc[gr][gc] = mac_active ? {{(CONTRIB_W-G_WIDTH-SPIKE_SHIFT){1'b0}},
                                               g_rc[gr][gc][G_WIDTH-1:SPIKE_SHIFT]}
                                          : {CONTRIB_W{1'b0}};
        end
      end
    end
  endgenerate

  integer cr, cc;
  reg [CONTRIB_W-1:0] col_sum [0:N_COLS-1];

  always @(*) begin
    for (cc = 0; cc < N_COLS; cc = cc + 1) begin
      col_sum[cc] = {CONTRIB_W{1'b0}};
      for (cr = 0; cr < N_ROWS; cr = cr + 1)
        col_sum[cc] = col_sum[cc] + i_rc[cr][cc];
    end
  end

  generate
    for (gc = 0; gc < N_COLS; gc = gc + 1) begin : COL_OUT
      assign col_current[gc*CONTRIB_W +: CONTRIB_W] = col_sum[gc];
    end
  endgenerate

endmodule
