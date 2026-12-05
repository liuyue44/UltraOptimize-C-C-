// Fixture 3: Safe Rust bounds-check elimination (zero unsafe) + 4x accumulator latency hiding.

pub fn dot_indexed_naive(a: &[f32], b: &[f32], n: usize) -> f32 {
    let mut sum = 0.0f32;
    // Emits panic_bounds_check on every iteration and serializes single FMA accumulator
    for i in 0..n {
        sum += a[i] * b[i];
    }
    sum
}

pub fn dot_chunks_safe(a: &[f32], b: &[f32], n: usize) -> f32 {
    let a = &a[..n];
    let b = &b[..n];
    let (ac, ar) = a.as_chunks::<4>();
    let (bc, br) = b.as_chunks::<4>();
    let (mut s0, mut s1, mut s2, mut s3) = (0.0f32, 0.0f32, 0.0f32, 0.0f32);
    for (x, y) in ac.iter().zip(bc.iter()) {
        s0 += x[0] * y[0];
        s1 += x[1] * y[1];
        s2 += x[2] * y[2];
        s3 += x[3] * y[3];
    }
    let tail: f32 = ar.iter().zip(br.iter()).map(|(x, y)| x * y).sum();
    (s0 + s1) + (s2 + s3) + tail
}
