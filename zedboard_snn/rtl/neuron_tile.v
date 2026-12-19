`timescale 1ns / 1ps
/* verilator lint_off BLKSEQ */
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
// neuron_tile.v — Mosaic Neuron Tile (N-tile): LIF integrate-and-fire unit
// Presynaptic inputs arrive as graded currents from routing tiles (N/S/E/W/sensor).

module neuron_tile #(
  parameter VAL_W       = 12,
  parameter V_THRESH    = 12'd120,
  parameter LEAK        = 12'd5,
  parameter REF_FRAMES  = 4'd2
)(
  input  wire             clk,
  input  wire             rst,
  input  wire             active,
  input  wire             integrate_en,
  input  wire [VAL_W-1:0] in_n,
  input  wire [VAL_W-1:0] in_s,
  input  wire [VAL_W-1:0] in_e,
  input  wire [VAL_W-1:0] in_w,
  input  wire [VAL_W-1:0] in_sensor,
  output reg              spike_out,
  output reg [VAL_W-1:0]  v_mem,
  output reg [3:0]        ref_cnt
);

  reg [VAL_W:0] v_sum;
  reg [VAL_W:0] v_tmp;

  always @(posedge clk) begin
    if (rst) begin
      spike_out <= 1'b0;
      v_mem     <= {VAL_W{1'b0}};
      ref_cnt   <= 4'd0;
    end else if (!active) begin
      spike_out <= 1'b0;
      v_mem     <= {VAL_W{1'b0}};
      ref_cnt   <= 4'd0;
    end else if (ref_cnt != 4'd0) begin
      ref_cnt   <= ref_cnt - 4'd1;
      spike_out <= 1'b0;
      v_mem     <= {VAL_W{1'b0}};
    end else if (integrate_en) begin
      v_sum = in_n + in_s + in_e + in_w + in_sensor;
      if (v_mem > LEAK)
        v_tmp = {1'b0, v_mem - LEAK} + {1'b0, v_sum};
      else
        v_tmp = {1'b0, v_sum};

      if (v_tmp >= {1'b0, V_THRESH}) begin
        spike_out <= 1'b1;
        v_mem     <= {VAL_W{1'b0}};
        ref_cnt   <= REF_FRAMES;
      end else begin
        spike_out <= 1'b0;
        if (v_tmp[VAL_W])
          v_mem <= {VAL_W{1'b1}};
        else
          v_mem <= v_tmp[VAL_W-1:0];
      end
    end else begin
      spike_out <= 1'b0;
    end
  end

endmodule
