`timescale 1ns / 1ps
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
// memristor_cell.v — Digital VTEAM memristor synapse (1T1R crosspoint)
//
// Emulates the Voltage ThrEshold Adaptive Memristor model used in SPICE:
//   cadence/memristor_vteam.va  (Ron/Roff, state w, v_off/v_on thresholds)
//
// Digital mapping (w = state, 0 .. STATE_MAX):
//   w -> w_on  (0)     : Ron  -> G_MAX (high conductance / potentiated)
//   w -> w_off (MAX)   : Roff -> G_MIN (low conductance / depressed)
//
//   G(w) = G_MAX - (w * (G_MAX - G_MIN)) / STATE_MAX
//   R(w) ~ Ron + (Roff - Ron) * w / STATE_MAX   (inverse of conductance)
//
// VTEAM update rules (discrete):
//   potentiate_en : w decreases (v < v_on branch — filament grows, Ron)
//   depress_en    : w increases (v > v_off branch — filament shrinks, Roff)
//   set_en        : load w from target conductance (supervised training)

module memristor_cell #(
  parameter integer N_STATES = 256,
  parameter integer STATE_W  = 8,
  parameter integer G_WIDTH  = 8,
  parameter [G_WIDTH-1:0] G_MIN  = 8'd1,
  parameter [G_WIDTH-1:0] G_MAX  = 8'd250,
  parameter [G_WIDTH-1:0] G_INIT = 8'd10,
  // VTEAM rate constants (discrete steps per frame; see k_off/k_on in .va)
  parameter [STATE_W-1:0] K_POT = 8'd32,
  parameter [STATE_W-1:0] K_DEP = 8'd8
)(
  input  wire                     clk,
  input  wire                     rst,
  input  wire                     potentiate_en,
  input  wire                     depress_en,
  input  wire [STATE_W-1:0]       steps,
  input  wire                     set_en,
  input  wire [G_WIDTH-1:0]       set_g_val,
  output wire [G_WIDTH-1:0]       g_out
);

  localparam integer STATE_MAX = N_STATES - 1;
  localparam [G_WIDTH-1:0] G_SPAN = G_MAX - G_MIN;
  localparam [STATE_W-1:0] INIT_W =
      ((G_MAX - G_INIT) * STATE_MAX) / G_SPAN;

  reg [STATE_W-1:0] w;

  function automatic [STATE_W-1:0] clamp_w;
    input [STATE_W:0] v;
    begin
      if (v < 0)
        clamp_w = {STATE_W{1'b0}};
      else if (v > STATE_MAX)
        clamp_w = STATE_MAX[STATE_W-1:0];
      else
        clamp_w = v[STATE_W-1:0];
    end
  endfunction

  function automatic [STATE_W-1:0] g_to_w;
    input [G_WIDTH-1:0] g;
    reg [15:0] num;
    begin
      if (g >= G_MAX)
        g_to_w = {STATE_W{1'b0}};
      else if (g <= G_MIN)
        g_to_w = STATE_MAX[STATE_W-1:0];
      else begin
        num = (G_MAX - g) * STATE_MAX;
        g_to_w = num / G_SPAN;
      end
    end
  endfunction

  wire [15:0] w_scaled = w * G_SPAN;
  assign g_out = G_MAX - w_scaled[15:8];

  wire [STATE_W-1:0] step_val = depress_en ? K_DEP : (steps != 0 ? steps : K_POT);

  always @(posedge clk) begin
    if (rst) begin
      w <= INIT_W;
    end else if (set_en) begin
      w <= g_to_w(set_g_val);
    end else if (potentiate_en) begin
      // VTEAM ON: w moves toward w_on (Ron, high G)
      if (w >= step_val)
        w <= w - step_val;
      else
        w <= {STATE_W{1'b0}};
    end else if (depress_en) begin
      // VTEAM OFF: w moves toward w_off (Roff, low G)
      w <= clamp_w(w + step_val);
    end
  end

endmodule
