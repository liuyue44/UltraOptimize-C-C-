// Fixture 2: Coupled Enabling+Payoff (AoS -> SoA + restrict) & Input Envelope size-threshold dispatch.
#include <cstddef>
#include <cstdint>

struct ParticleAoS {
    float x, vx;
    uint32_t tag;
    double debug_ts; // Cold field polluting 75% of every cache line
};

void step_aos_naive(ParticleAoS* p, const float* dt_ptr, int n) {
    // Signed int index + possible dt_ptr aliasing + AoS stride prevents clean vectorization
    for (int i = 0; i < n; ++i) {
        p[i].x += p[i].vx * (*dt_ptr);
    }
}

void step_soa_envelope(float* __restrict x, const float* __restrict vx, float dt, std::size_t n) {
    // Input Envelope guard: tiny n avoids vector prologue/unroll setup overhead
    if (n < 32) {
        for (std::size_t i = 0; i < n; ++i) x[i] += vx[i] * dt;
        return;
    }
    for (std::size_t i = 0; i < n; ++i) {
        x[i] += vx[i] * dt;
    }
}
