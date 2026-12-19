`timescale 1ns / 1ps
// snn_car.v — Top-level SNN (module snn_car) for Quartus / Compcarta ASIC flow
/* verilator lint_off BLKSEQ */
/* verilator lint_off WIDTHEXPAND */
/* verilator lint_off WIDTHTRUNC */
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNUSEDPARAM */

module snn_car #(parameter CLK_FREQ = 50000000, parameter BAUD = 115200)(
    input  clk,
    input  rst,
    input  uart_rx,
    output uart_tx,
    output [9:0] leds
);

  wire [7:0] d;
  wire v;

  uart_rx #(.CLK_FREQ(CLK_FREQ), .BAUD(BAUD)) RX (
      .clk(clk), .rst(rst), .rx(uart_rx), .data(d), .valid(v)
  );

  wire [11:0] s0, s1, s2, s3;
  wire [7:0]  mask;
  wire        fv;

  frame_rx FR (
      .clk(clk), .rst(rst),
      .rx_data(d), .rx_valid(v),
      .s0(s0), .s1(s1), .s2(s2), .s3(s3),
      .btn_mask(mask), .frame_valid(fv)
  );

  wire [5:0] arch_n_h1, arch_n_h2, arch_timesteps;
  wire [4:0] arch_fanout;
  wire [63:0]  in_route;
  wire [159:0] h1_src;
  wire [31:0]  tile_active;
  wire [27:0]  mesh_h_link;
  wire [23:0]  mesh_v_link;
  wire [127:0] out_en;
  wire       arch_updated;

  wire [3:0]  dir_bits;
  wire [31:0] h_spike;
  wire [255:0] monitor_v_h;
  wire [15:0] v_o0, v_o1, v_o2, v_o3;
  wire        core_done;

  wire [4:0]  cond_io_pot_cnt;
  wire [4:0]  cond_io_dorm_cnt;
  wire [7:0]  cond_io_avg;
  wire [35:0] cond_io_sensor_sum;
  wire [7:0]  cond_h_peak;
  wire [5:0]  cond_h_dorm_rows;
  wire [255:0] cond_h_row_sum;
  wire [63:0]  cond_h_argmax_out;

  snn_core CORE (
      .clk(clk), .rst(rst), .frame_valid(fv),
      .s0(s0), .s1(s1), .s2(s2), .s3(s3),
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
      .v_o0(v_o0), .v_o1(v_o1), .v_o2(v_o2), .v_o3(v_o3),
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
    .N_H(32), .N_OUT(4), .N_IN(4), .SRC_W(2)
  ) ARCH (
    .clk(clk),
    .rst(rst),
    .frame_valid(fv),
    .train(mask[0]),
    .s0(s0), .s1(s1), .s2(s2), .s3(s3),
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

  reg  [7:0] tx_data;
  reg        tx_start;
  wire       tx_ready;

  uart_tx #(.CLK_FREQ(CLK_FREQ), .BAUD(BAUD)) TX (
      .clk(clk), .rst(rst),
      .data(tx_data), .valid(tx_start),
      .tx(uart_tx), .ready(tx_ready)
  );

  assign leds[0] = dir_bits[0];
  assign leds[1] = dir_bits[1];
  assign leds[2] = dir_bits[2];
  assign leds[3] = arch_updated;
  assign leds[4] = core_done;
  assign leds[5] = fv;
  assign leds[6] = mask[0];
  assign leds[7] = v;
  assign leds[8] = dir_bits[3];

  reg [25:0] hb_cnt;
  always @(posedge clk) begin
      if (rst) hb_cnt <= 0;
      else hb_cnt <= hb_cnt + 1;
  end
  assign leds[9] = hb_cnt[25];

  localparam TX_BYTES = 58;
  localparam PAYLOAD_LEN = 56;

  reg [2:0]  tx_state;
  reg [5:0]  tx_idx;
  reg [7:0]  tx_buf [0:TX_BYTES-1];
  reg        done_d;

  integer i;

  always @(posedge clk) begin
    if (rst) begin
      tx_state <= 0;
      tx_start <= 0;
      tx_idx   <= 0;
      done_d   <= 1'b0;
    end else begin
      tx_start <= 0;
      done_d <= core_done;

      case (tx_state)
        0: begin
          if (done_d) begin
            tx_buf[0]  <= 8'hBB;
            tx_buf[1]  <= PAYLOAD_LEN[7:0];

            for (i = 0; i < 32; i = i + 1)
               tx_buf[2+i] <= monitor_v_h[i*8 +: 8];

            tx_buf[34] <= v_o0[7:0];
            tx_buf[35] <= v_o1[7:0];
            tx_buf[36] <= v_o2[7:0];
            tx_buf[37] <= v_o3[7:0];

            tx_buf[38] <= h_spike[7:0];
            tx_buf[39] <= h_spike[15:8];
            tx_buf[40] <= h_spike[23:16];
            tx_buf[41] <= h_spike[31:24];

            tx_buf[42] <= {4'b0000, dir_bits};
            tx_buf[43] <= {2'b00, arch_n_h1};
            tx_buf[44] <= {2'b00, arch_n_h2};
            tx_buf[45] <= {3'b000, arch_fanout};
            tx_buf[46] <= {2'b00, arch_timesteps};

            tx_buf[47] <= tile_active[7:0];
            tx_buf[48] <= tile_active[15:8];
            tx_buf[49] <= tile_active[23:16];
            tx_buf[50] <= tile_active[31:24];

            tx_buf[51] <= mesh_h_link[7:0];
            tx_buf[52] <= mesh_h_link[15:8];
            tx_buf[53] <= mesh_h_link[23:16];
            tx_buf[54] <= {4'b0000, mesh_h_link[27:24]};

            tx_buf[55] <= mesh_v_link[7:0];
            tx_buf[56] <= mesh_v_link[15:8];
            tx_buf[57] <= mesh_v_link[23:16];

            tx_idx   <= 0;
            tx_state <= 1;
          end
        end

        1: begin
          if (tx_ready) begin
            tx_data  <= tx_buf[tx_idx];
            tx_start <= 1;
            tx_state <= 2;
          end
        end

        2: begin
          if (!tx_ready) tx_state <= 3;
        end

        3: begin
          if (tx_ready) begin
            if (tx_idx == TX_BYTES - 1)
              tx_state <= 0;
            else begin
              tx_idx   <= tx_idx + 1;
              tx_state <= 1;
            end
          end
        end
      endcase
    end
  end

endmodule
