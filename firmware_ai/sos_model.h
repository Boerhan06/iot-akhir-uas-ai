/*
 * Smart SOS Gesture Wristband — Auto-Generated TinyML Model (Random Forest)
 * Generated at : 2026-11-30 05:11:37
 * Model Version: rf_v1.0
 * Trees        : 15 | Total Nodes: 119
 * Features     : 34 (harus cocok dengan sos_features.h)
 * Target       : ESP32-S3 SuperMini (Zero-Dependency Pure C++)
 */

#ifndef SOS_MODEL_H
#define SOS_MODEL_H

#define SOS_MODEL_VERSION  "rf_v1.0"
#define SOS_NUM_TREES      15
#define SOS_PROB_THRESHOLD 0.5330f

static inline float _sos_tree_0(const float* f) {
    if (f[33] <= 556.3041f) {
        return 0.0f;
    } else {
        if (f[24] <= 1.206672f) {
            if (f[8] <= 0.8246786f) {
                if (f[22] <= 31.48369f) {
                    return 1.0f;
                } else {
                    return 0.0f;
                }
            } else {
                return 1.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_1(const float* f) {
    if (f[11] <= 371.6662f) {
        return 0.0f;
    } else {
        if (f[17] <= 96.25637f) {
            if (f[4] <= 0.3696233f) {
                return 0.0f;
            } else {
                return 1.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_2(const float* f) {
    if (f[10] <= 95.61149f) {
        return 0.0f;
    } else {
        if (f[16] <= 344.8664f) {
            if (f[33] <= 556.3041f) {
                return 0.0f;
            } else {
                if (f[25] <= 0.1679311f) {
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

static inline float _sos_tree_3(const float* f) {
    if (f[12] <= 97.1773f) {
        return 0.0f;
    } else {
        if (f[6] <= 0.8927855f) {
            return 1.0f;
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_4(const float* f) {
    if (f[31] <= 198.6624f) {
        if (f[31] <= 193.83f) {
            return 0.0f;
        } else {
            if (f[16] <= 168.0742f) {
                return 0.8f;
            } else {
                return 0.0f;
            }
        }
    } else {
        if (f[28] <= 1.184594f) {
            if (f[6] <= 0.8970591f) {
                return 1.0f;
            } else {
                return 0.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_5(const float* f) {
    if (f[32] <= 104.6297f) {
        return 0.0f;
    } else {
        if (f[21] <= 316.3258f) {
            if (f[5] <= 1.407681f) {
                return 0.0f;
            } else {
                return 1.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_6(const float* f) {
    if (f[22] <= 25.08733f) {
        return 0.0f;
    } else {
        if (f[5] <= 1.747543f) {
            return 0.0f;
        } else {
            if (f[26] <= 1.609508f) {
                return 1.0f;
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_7(const float* f) {
    if (f[32] <= 104.6297f) {
        return 0.0f;
    } else {
        if (f[22] <= 85.08727f) {
            if (f[3] <= -0.1002736f) {
                return 0.0f;
            } else {
                if (f[6] <= 0.920072f) {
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

static inline float _sos_tree_8(const float* f) {
    if (f[12] <= 97.11729f) {
        return 0.0f;
    } else {
        if (f[26] <= 1.52441f) {
            if (f[25] <= 0.1645239f) {
                if (f[14] <= 6.334811f) {
                    return 1.0f;
                } else {
                    return 0.75f;
                }
            } else {
                return 0.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_9(const float* f) {
    if (f[4] <= 0.4754245f) {
        return 0.0f;
    } else {
        if (f[24] <= 1.180395f) {
            return 1.0f;
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_10(const float* f) {
    if (f[6] <= 0.8890707f) {
        if (f[8] <= 0.7862477f) {
            if (f[6] <= 0.881553f) {
                return 0.0f;
            } else {
                return 0.75f;
            }
        } else {
            if (f[11] <= 352.9065f) {
                return 0.0f;
            } else {
                return 1.0f;
            }
        }
    } else {
        return 0.0f;
    }
}

static inline float _sos_tree_11(const float* f) {
    if (f[30] <= 46.26529f) {
        return 0.0f;
    } else {
        if (f[26] <= 1.52441f) {
            if (f[31] <= 229.6926f) {
                if (f[10] <= 117.7777f) {
                    return 1.0f;
                } else {
                    return 0.4f;
                }
            } else {
                return 1.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_12(const float* f) {
    if (f[4] <= 0.473336f) {
        return 0.0f;
    } else {
        if (f[22] <= 45.09592f) {
            if (f[19] <= 7.861232f) {
                return 1.0f;
            } else {
                return 0.0f;
            }
        } else {
            if (f[33] <= 749.8106f) {
                return 0.0f;
            } else {
                return 0.8571429f;
            }
        }
    }
}

static inline float _sos_tree_13(const float* f) {
    if (f[4] <= 0.4742161f) {
        return 0.0f;
    } else {
        if (f[20] <= 86.02836f) {
            if (f[12] <= 70.08219f) {
                return 0.0f;
            } else {
                return 1.0f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_14(const float* f) {
    if (f[32] <= 105.0152f) {
        return 0.0f;
    } else {
        if (f[23] <= 0.1161616f) {
            return 0.0f;
        } else {
            if (f[4] <= 0.3736698f) {
                return 0.0f;
            } else {
                return 1.0f;
            }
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
    sum += _sos_tree_5(f);
    sum += _sos_tree_6(f);
    sum += _sos_tree_7(f);
    sum += _sos_tree_8(f);
    sum += _sos_tree_9(f);
    sum += _sos_tree_10(f);
    sum += _sos_tree_11(f);
    sum += _sos_tree_12(f);
    sum += _sos_tree_13(f);
    sum += _sos_tree_14(f);
    return sum / 15.0f;
}

/* Mengembalikan 1 jika SOS terdeteksi (proba >= SOS_PROB_THRESHOLD), else 0. */
static inline int sos_predict(const float* f) {
    return (sos_predict_proba(f) >= SOS_PROB_THRESHOLD) ? 1 : 0;
}

#endif  // SOS_MODEL_H
