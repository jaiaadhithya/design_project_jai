`timescale 1ns / 1ps
// mcp3208_spi.v — Poll MCP3208 (12-bit SPI ADC), 4 channels -> s0..s3

module mcp3208_spi #(
  parameter integer CLK_HZ  = 125000000,
  parameter integer SCK_HZ  = 1000000,
  parameter integer POLL_HZ = 50,
  parameter integer CH0     = 0,
  parameter integer CH1     = 1,
  parameter integer CH2     = 2,
  parameter integer CH3     = 3
)(
  input  wire        clk,
  input  wire        rst,
  output reg         adc_sck,
  output reg         adc_mosi,
  input  wire        adc_miso,
  output reg         adc_cs,
  output reg [11:0]  s0,
  output reg [11:0]  s1,
  output reg [11:0]  s2,
  output reg [11:0]  s3,
  output reg         frame_valid
);

  localparam integer SCK_DIV  = (CLK_HZ / (2 * SCK_HZ)) - 1;
  localparam integer POLL_DIV = (CLK_HZ / POLL_HZ) - 1;

  reg [31:0] poll_cnt;
  reg [1:0]  state;
  reg [4:0]  bit_idx;
  reg [31:0] sck_cnt;
  reg [4:0]  tx_shift;
  reg [13:0] rx_shift;
  reg [1:0]  ch_idx;
  reg [11:0] ch0_r, ch1_r, ch2_r;
  reg [2:0]  ch_sel;

  always @(posedge clk) begin
    if (rst) begin
      poll_cnt    <= 0;
      state       <= 0;
      bit_idx     <= 0;
      sck_cnt     <= 0;
      adc_sck     <= 0;
      adc_mosi    <= 0;
      adc_cs      <= 1;
      frame_valid <= 0;
      s0 <= 0;
      s1 <= 0;
      s2 <= 0;
      s3 <= 0;
      ch0_r <= 0;
      ch1_r <= 0;
      ch2_r <= 0;
    end else begin
      frame_valid <= 0;

      case (state)
        0: begin
          adc_cs  <= 1;
          adc_sck <= 0;
          if (poll_cnt >= POLL_DIV) begin
            poll_cnt <= 0;
            ch_idx   <= 0;
            state    <= 1;
          end else begin
            poll_cnt <= poll_cnt + 1;
          end
        end

        1: begin
          case (ch_idx)
            0: ch_sel = CH0[2:0];
            1: ch_sel = CH1[2:0];
            2: ch_sel = CH2[2:0];
            default: ch_sel = CH3[2:0];
          endcase
          tx_shift <= {1'b1, 1'b1, ch_sel};
          bit_idx  <= 0;
          rx_shift <= 0;
          adc_cs   <= 0;
          sck_cnt  <= 0;
          adc_sck  <= 0;
          state    <= 2;
        end

        2: begin
          if (sck_cnt >= SCK_DIV) begin
            sck_cnt <= 0;
            adc_sck <= ~adc_sck;
            if (adc_sck) begin
              adc_mosi <= tx_shift[4];
              tx_shift <= {1'b0, tx_shift[4:1]};
              rx_shift <= {rx_shift[12:0], adc_miso};
              if (bit_idx == 13) begin
                adc_sck <= 0;
                if (ch_idx == 0)
                  ch0_r <= rx_shift[11:0];
                else if (ch_idx == 1)
                  ch1_r <= rx_shift[11:0];
                else if (ch_idx == 2)
                  ch2_r <= rx_shift[11:0];
                else begin
                  s0 <= ch0_r;
                  s1 <= ch1_r;
                  s2 <= ch2_r;
                  s3 <= rx_shift[11:0];
                  frame_valid <= 1;
                end
                if (ch_idx == 3) begin
                  adc_cs <= 1;
                  state  <= 0;
                end else begin
                  ch_idx <= ch_idx + 1;
                  state  <= 1;
                end
              end else begin
                bit_idx <= bit_idx + 1;
              end
            end
          end else begin
            sck_cnt <= sck_cnt + 1;
          end
        end

        default: state <= 0;
      endcase
    end
  end

endmodule
