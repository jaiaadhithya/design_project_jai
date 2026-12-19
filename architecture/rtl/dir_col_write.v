`timescale 1ns / 1ps
// dir_col_write.v — Button-to-column overwrite circuit for the 4x4.
//
// Priority is wired, not stored: front, then back, then left, then right.
// col_wr is one-hot. A high bit means "overwrite this column" for this cycle.
// Sensor rows stay connected either way. This circuit only steers the write.

module dir_col_write (
  input  wire front,
  input  wire back,
  input  wire left,
  input  wire right,
  input  wire train,
  input  wire allow,
  output wire [3:0] col_wr
);

  wire sel_front = front;
  wire sel_back  = back  & ~front;
  wire sel_left  = left  & ~front & ~back;
  wire sel_right = right & ~front & ~back & ~left;

  wire any_dir = sel_front | sel_back | sel_left | sel_right;
  wire fire    = train & allow & any_dir;

  assign col_wr[0] = fire & sel_front;
  assign col_wr[1] = fire & sel_back;
  assign col_wr[2] = fire & sel_left;
  assign col_wr[3] = fire & sel_right;

endmodule
