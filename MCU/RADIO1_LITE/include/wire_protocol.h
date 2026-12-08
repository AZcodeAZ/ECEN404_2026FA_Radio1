#pragma once
#include <stddef.h>
#include <stdint.h>

namespace WireProtocol {
constexpr uint16_t kAdcFrameSamples = 240;
constexpr uint16_t kMaxDacFrameSamples = 480;
constexpr size_t kHeaderBytes = 4;
constexpr uint32_t kInterByteTimeoutMs = 50;
constexpr uint16_t kMaxCode = 4095;

inline void putLe16(uint8_t *out, uint16_t n) {
  out[0] = static_cast<uint8_t>(n);
  out[1] = static_cast<uint8_t>(n >> 8);
}

inline size_t encodeAdcFrame(uint8_t *out, const uint16_t *codes, uint16_t count) {
  out[0] = 0xAA;
  out[1] = 0xBB;
  putLe16(out + 2, count);
  for (uint16_t i = 0; i < count; ++i) {
    putLe16(out + kHeaderBytes + 2 * i, codes[i] & kMaxCode);
  }
  return kHeaderBytes + 2 * count;
}

class DacFrameParser {
 public:
  void expire(uint32_t nowMs) {
    if (state_ != State::SyncFirst && nowMs - lastByteMs_ >= kInterByteTimeoutMs) {
      state_ = State::SyncFirst;
    }
  }

  // On true, read count() and codes() before feeding the next frame.
  bool push(uint8_t b, uint32_t nowMs) {
    expire(nowMs);
    lastByteMs_ = nowMs;
    switch (state_) {
      case State::SyncFirst:
        lookForSync(b);
        break;
      case State::SyncSecond:
        if (b == 0x55) {
          state_ = State::CountLow;
        } else {
          lookForSync(b);
        }
        break;
      case State::CountLow:
        count_ = b;
        state_ = State::CountHigh;
        break;
      case State::CountHigh:
        count_ |= static_cast<uint16_t>(b) << 8;
        received_ = 0;
        if (count_ && count_ <= kMaxDacFrameSamples) {
          state_ = State::CodeLow;
        } else if (count_ == 0x55AA) {
          state_ = State::CountLow; // A new sync replaced a truncated count.
        } else {
          lookForSync(b);
        }
        break;
      case State::CodeLow:
        low_ = b;
        state_ = State::CodeHigh;
        break;
      case State::CodeHigh:
        // The UI sends unsigned 12-bit codes, not signed PCM16. Reject
        // corrupted high bytes; 0xAA may be the start of the next header.
        if (b > 0x0F) {
          if (low_ == 0xAA && b == 0x55) {
            state_ = State::CountLow; // A new sync replaced a truncated sample.
          } else {
            lookForSync(b);
          }
          break;
        }
        codes_[received_++] = low_ | (static_cast<uint16_t>(b) << 8);
        if (received_ == count_) {
          state_ = State::SyncFirst;
          return true;
        }
        state_ = State::CodeLow;
        break;
    }
    return false;
  }

  const uint16_t *codes() const { return codes_; }
  uint16_t count() const { return count_; }

 private:
  enum class State : uint8_t { SyncFirst, SyncSecond, CountLow, CountHigh, CodeLow, CodeHigh };
  void lookForSync(uint8_t b) { state_ = b == 0xAA ? State::SyncSecond : State::SyncFirst; }

  State state_ = State::SyncFirst;
  uint32_t lastByteMs_ = 0;
  uint16_t count_ = 0;
  uint16_t received_ = 0;
  uint8_t low_ = 0;
  uint16_t codes_[kMaxDacFrameSamples] = {};
};
}
