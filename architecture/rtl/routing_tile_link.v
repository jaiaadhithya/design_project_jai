`timescale 1ns / 1ps
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
// routing_tile_link.v — Mosaic Routing Tile (R-tile) between two Neuron Tiles
// Converts a presynaptic spike into postsynaptic injection current (synaptic drive).

module routing_tile_link #(
  parameter VAL_W    = 12,
  parameter SPIKE_CUR = 12'd80
)(
  input  wire             spike_in,
  input  wire             link_en,
  output wire [VAL_W-1:0] current_out
);

  assign current_out = (spike_in && link_en) ? SPIKE_CUR : {VAL_W{1'b0}};

endmodule
