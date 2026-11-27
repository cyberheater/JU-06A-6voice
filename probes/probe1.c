/* probe 1: an inert 64 KB blob. Nothing calls it; it only proves the image extension + copy + heap move. */
const unsigned int hdr[4] __attribute__((section(".hdr"), used)) = { 0x31584953u /* 'SIX1' */, 0, 0, 0 };
#define P(i) (0x5A5A0000u + (i))
#define R8(i) P(i),P(i+1),P(i+2),P(i+3),P(i+4),P(i+5),P(i+6),P(i+7)
#define R64(i) R8(i),R8(i+8),R8(i+16),R8(i+24),R8(i+32),R8(i+40),R8(i+48),R8(i+56)
#define R512(i) R64(i),R64(i+64),R64(i+128),R64(i+192),R64(i+256),R64(i+320),R64(i+384),R64(i+448)
const unsigned int fill[16384] __attribute__((used)) = { R512(0),R512(512),R512(1024),R512(1536),R512(2048),R512(2560),R512(3072),R512(3584),
  R512(4096),R512(4608),R512(5120),R512(5632),R512(6144),R512(6656),R512(7168),R512(7680),
  R512(8192),R512(8704),R512(9216),R512(9728),R512(10240),R512(10752),R512(11264),R512(11776),
  R512(12288),R512(12800),R512(13312),R512(13824),R512(14336),R512(14848),R512(15360),R512(15872) };
