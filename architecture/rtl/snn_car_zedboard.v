`timescale 1ns / 1ps
// snn_car_zedboard.v — ZedBoard top: MCP3208 sensors + on-board buttons (no Arduino)
// SNN RTL (snn_core, arch_manager, crossbars, mesh) unchanged.

module snn_car_zedboard #(
  parameter integer CLK_HZ = 125000000,
  parameter integer BAUD   = 115200
)(
  input  wire       clk_125,
  input  wire       rst,
  input  wire       btn_train,
  input  wire       btn_front,
  input  wire       btn_back,
  input  wire       btn_left,
  input  wire       btn_right,
  output wire       adc_sck,
  output wire       adc_mosi,
  input  wire       adc_miso,
  output wire       adc_cs,
  output wire [7:0] leds
);

  wire [11:0] s0, s1, s2, s3;
  wire        fv;
  wire [7:0]  mask;

  // btn_mask: [0]=train, [1]=left, [2]=right, [3]=front, [4]=back (snn_core)
  assign mask = {3'b000, btn_back, btn_front, btn_right, btn_left, btn_train};

  mcp3208_spi #(
    .CLK_HZ(CLK_HZ),
    .SCK_HZ(1000000),
    .POLL_HZ(50)
  ) ADC (
    .clk(clk_125),
    .rst(rst),
    .adc_sck(adc_sck),
    .adc_mosi(adc_mosi),
    .adc_miso(adc_miso),
    .adc_cs(adc_cs),
    .s0(s0),
    .s1(s1),
    .s2(s2),
    .s3(s3),
    .frame_valid(fv)
  );

  wire [5:0] arch_n_h1, arch_n_h2, arch_timesteps;
  wire [4:0] arch_fanout;
  wire [63:0]  in_route;
  wire [159:0] h1_src;
  wire [31:0]  tile_active;
  wire [27:0]  mesh_h_link;
  wire [23:0]  mesh_v_link;
  wire [127:0] out_en;
  wire         arch_updated;

  wire [3:0]   dir_bits;
  wire [31:0]  h_spike;
  wire [255:0] monitor_v_h;
  wire [15:0]  v_o0, v_o1, v_o2, v_o3;
  wire         core_done;

  wire [4:0]   cond_io_pot_cnt;
  wire [4:0]   cond_io_dorm_cnt;
  wire [7:0]   cond_io_avg;
  wire [35:0]  cond_io_sensor_sum;
  wire [7:0]   cond_h_peak;
  wire [5:0]   cond_h_dorm_rows;
  wire [255:0] cond_h_row_sum;
  wire [63:0]  cond_h_argmax_out;

  snn_core CORE (
    .clk(clk_125),
    .rst(rst),
    .frame_valid(fv),
    .s0(s0),
    .s1(s1),
    .s2(s2),
    .s3(s3),
    .btn_mask(mask),
    .cfg_n_h1(arch_n_h1),
    .cfg_n_h2(arch_n_h2),
    .cfg_fanout(arch_fanout),
    .cfg_timesteps(arch_timesteps),
    .cfg_in_route(in_route),
    .cfg_h1_src(h1_src),
    .cfg_tile_active(tile_active),
    .cfg_mesh_h_link(mesh_h_link),
    .cfg_mesh_v_link(mesh_v_link),
    .cfg_out_en(out_en),
    .frame_done(core_done),
    .dir_bits(dir_bits),
    .h_spike(h_spike),
    .monitor_v_h(monitor_v_h),
    .v_o0(v_o0),
    .v_o1(v_o1),
    .v_o2(v_o2),
    .v_o3(v_o3),
    .cond_io_pot_cnt(cond_io_pot_cnt),
    .cond_io_dorm_cnt(cond_io_dorm_cnt),
    .cond_io_avg(cond_io_avg),
    .cond_io_sensor_sum(cond_io_sensor_sum),
    .cond_h_peak(cond_h_peak),
    .cond_h_dorm_rows(cond_h_dorm_rows),
    .cond_h_row_sum(cond_h_row_sum),
    .cond_h_argmax_out(cond_h_argmax_out)
  );

  arch_manager #(
    .N_H(32),
    .N_OUT(4),
    .N_IN(4),
    .SRC_W(2)
  ) ARCH (
    .clk(clk_125),
    .rst(rst),
    .frame_valid(fv),
    .train(btn_train),
    .s0(s0),
    .s1(s1),
    .s2(s2),
    .s3(s3),
    .cond_io_pot_cnt(cond_io_pot_cnt),
    .cond_io_dorm_cnt(cond_io_dorm_cnt),
    .cond_io_avg(cond_io_avg),
    .cond_io_sensor_sum(cond_io_sensor_sum),
    .cond_h_peak(cond_h_peak),
    .cond_h_dorm_rows(cond_h_dorm_rows),
    .cond_h_row_sum(cond_h_row_sum),
    .cond_h_argmax_out(cond_h_argmax_out),
    .n_h1(arch_n_h1),
    .n_h2(arch_n_h2),
    .fanout(arch_fanout),
    .timesteps(arch_timesteps),
    .in_route(in_route),
    .h1_src(h1_src),
    .tile_active(tile_active),
    .mesh_h_link(mesh_h_link),
    .mesh_v_link(mesh_v_link),
    .out_en(out_en),
    .arch_updated(arch_updated)
  );

  reg [26:0] hb_cnt;
  always @(posedge clk_125) begin
    if (rst)
      hb_cnt <= 0;
    else
      hb_cnt <= hb_cnt + 1;
  end

  assign leds[0] = dir_bits[0];
  assign leds[1] = dir_bits[1];
  assign leds[2] = dir_bits[2];
  assign leds[3] = dir_bits[3];
  assign leds[4] = arch_updated;
  assign leds[5] = core_done;
  assign leds[6] = fv;
  assign leds[7] = hb_cnt[26];

endmodule
