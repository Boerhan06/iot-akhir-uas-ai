/*
 * Smart SOS Gesture Wristband — Auto-Generated TinyML Model (Random Forest)
 * Generated at : 2026-11-30 21:54:38
 * Model Version: rf_v1.0
 * Trees        : 5 | Total Nodes: 41
 * Features     : 38 (harus cocok dengan sos_features.h)
 * Target       : ESP32-S3 SuperMini (Zero-Dependency Pure C++)
 */

#ifndef SOS_MODEL_H
#define SOS_MODEL_H

#define SOS_MODEL_VERSION  "rf_v1.0"
#define SOS_NUM_TREES      5
#define SOS_PROB_THRESHOLD 0.6000f

static inline float _sos_tree_0(const float* f) {
    if (f[33] <= 540.8736f) {
        return 0.0f;
    } else {
        if (f[23] <= 0.1060606f) {
            if (f[26] <= 1.425357f) {
                return 0.6666667f;
            } else {
                return 0.0f;
            }
        } else {
            if (f[37] <= 94.42888f) {
                if (f[29] <= 93.76629f) {
                    return 0.6666667f;
                } else {
                    return 1.0f;
                }
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_1(const float* f) {
    if (f[35] <= 113.2832f) {
        return 0.0f;
    } else {
        if (f[26] <= 1.809877f) {
            return 1.0f;
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_2(const float* f) {
    if (f[6] <= 0.8908626f) {
        if (f[29] <= 73.1613f) {
            return 0.0f;
        } else {
            return 1.0f;
        }
    } else {
        if (f[34] <= 31.72305f) {
            return 0.0f;
        } else {
            if (f[29] <= 202.8864f) {
                return 0.9f;
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_3(const float* f) {
    if (f[12] <= 94.14635f) {
        return 0.0f;
    } else {
        if (f[22] <= 101.5264f) {
            if (f[6] <= 0.9195036f) {
                return 1.0f;
            } else {
                return 0.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_4(const float* f) {
    if (f[32] <= 106.4946f) {
        return 0.0f;
    } else {
        if (f[20] <= 84.70039f) {
            if (f[36] <= 8.309937f) {
                return 0.0f;
            } else {
                if (f[6] <= 0.9265678f) {
                    return 1.0f;
                } else {
                    return 0.0f;
                }
            }
        } else {
            return 0.0f;
        }
    }
}

/* Mengembalikan probabilitas kelas SOS dalam rentang [0.0, 1.0]. */
static inline float sos_predict_proba(const float* f) {
    float sum = 0.0f;
    sum += _sos_tree_0(f);
    sum += _sos_tree_1(f);
    sum += _sos_tree_2(f);
    sum += _sos_tree_3(f);
    sum += _sos_tree_4(f);
    return sum / 5.0f;
}

/* Mengembalikan 1 jika SOS terdeteksi (proba >= SOS_PROB_THRESHOLD), else 0. */
static inline int sos_predict(const float* f) {
    return (sos_predict_proba(f) >= SOS_PROB_THRESHOLD) ? 1 : 0;
}

#endif  // SOS_MODEL_H
