/*
 * Smart SOS Gesture Wristband — Auto-Generated TinyML Model (Random Forest)
 * Generated at : 2026-12-06 00:36:02
 * Model Version: rf_v1.0
 * Trees        : 10 | Total Nodes: 220
 * Features     : 38 (harus cocok dengan sos_features.h)
 * Target       : ESP32-S3 SuperMini (Zero-Dependency Pure C++)
 */

#ifndef SOS_MODEL_H
#define SOS_MODEL_H

#define SOS_MODEL_VERSION  "rf_v1.0"
#define SOS_NUM_TREES      10
#define SOS_PROB_THRESHOLD 0.6500f

static inline float _sos_tree_0(const float* f) {
    if (f[16] <= 280.02f) {
        if (f[8] <= 1.2925f) {
            if (f[31] <= 508.5496f) {
                if (f[34] <= 7.844504f) {
                    return 0.09326425f;
                } else {
                    return 0.0f;
                }
            } else {
                if (f[1] <= 0.08958069f) {
                    return 1.0f;
                } else {
                    return 0.0f;
                }
            }
        } else {
            if (f[31] <= 520.5719f) {
                return 0.0f;
            } else {
                if (f[32] <= 230.7054f) {
                    return 0.4285714f;
                } else {
                    return 0.9826303f;
                }
            }
        }
    } else {
        if (f[30] <= 129.0799f) {
            return 0.0f;
        } else {
            if (f[6] <= 0.507745f) {
                if (f[6] <= 0.46728f) {
                    return 0.994863f;
                } else {
                    return 0.8571429f;
                }
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_1(const float* f) {
    if (f[30] <= 139.755f) {
        if (f[26] <= 0.9962156f) {
            if (f[25] <= 0.01331343f) {
                return 0.0f;
            } else {
                if (f[0] <= -0.318905f) {
                    return 0.0f;
                } else {
                    return 0.9508197f;
                }
            }
        } else {
            if (f[19] <= 50.47685f) {
                if (f[1] <= 0.0844489f) {
                    return 0.07865169f;
                } else {
                    return 0.0f;
                }
            } else {
                if (f[28] <= 1.065168f) {
                    return 0.0f;
                } else {
                    return 0.9166667f;
                }
            }
        }
    } else {
        if (f[34] <= 34.44428f) {
            if (f[22] <= 74.70322f) {
                return 1.0f;
            } else {
                return 0.0f;
            }
        } else {
            if (f[10] <= 194.7265f) {
                return 0.0f;
            } else {
                if (f[26] <= 1.436242f) {
                    return 0.9047619f;
                } else {
                    return 0.9955071f;
                }
            }
        }
    }
}

static inline float _sos_tree_2(const float* f) {
    if (f[12] <= 201.878f) {
        if (f[1] <= 0.09046014f) {
            if (f[28] <= 0.9282949f) {
                if (f[0] <= 0.009239998f) {
                    return 0.0f;
                } else {
                    return 0.9827586f;
                }
            } else {
                if (f[30] <= 28.97715f) {
                    return 0.0f;
                } else {
                    return 0.4016393f;
                }
            }
        } else {
            if (f[3] <= 0.8228301f) {
                return 0.0f;
            } else {
                if (f[33] <= 666.1747f) {
                    return 0.0f;
                } else {
                    return 0.9090909f;
                }
            }
        }
    } else {
        if (f[8] <= 1.002f) {
            if (f[19] <= -5.88365f) {
                return 0.8f;
            } else {
                return 0.0f;
            }
        } else {
            if (f[13] <= 0.2222222f) {
                if (f[0] <= 0.839705f) {
                    return 0.9868832f;
                } else {
                    return 0.0f;
                }
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_3(const float* f) {
    if (f[12] <= 201.878f) {
        if (f[26] <= 0.9968046f) {
            if (f[6] <= 0.85252f) {
                if (f[30] <= 29.34089f) {
                    return 0.0f;
                } else {
                    return 0.9583333f;
                }
            } else {
                return 1.0f;
            }
        } else {
            if (f[19] <= 50.47685f) {
                if (f[31] <= 521.294f) {
                    return 0.0179402f;
                } else {
                    return 0.3902439f;
                }
            } else {
                if (f[6] <= 0.5035951f) {
                    return 0.8571429f;
                } else {
                    return 0.0f;
                }
            }
        }
    } else {
        if (f[11] <= 858.205f) {
            if (f[10] <= 200.9977f) {
                return 1.0f;
            } else {
                return 0.0f;
            }
        } else {
            if (f[0] <= 0.839705f) {
                if (f[25] <= 0.1625444f) {
                    return 0.0f;
                } else {
                    return 0.9886972f;
                }
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_4(const float* f) {
    if (f[32] <= 224.2053f) {
        if (f[30] <= 126.6239f) {
            if (f[28] <= 0.9282949f) {
                if (f[11] <= 67.555f) {
                    return 0.9491525f;
                } else {
                    return 0.0f;
                }
            } else {
                if (f[8] <= 0.224f) {
                    return 0.06702413f;
                } else {
                    return 0.005878031f;
                }
            }
        } else {
            if (f[4] <= 0.3598792f) {
                if (f[26] <= 1.384842f) {
                    return 0.0f;
                } else {
                    return 0.9310345f;
                }
            } else {
                return 0.0f;
            }
        }
    } else {
        if (f[26] <= 1.406442f) {
            return 0.0f;
        } else {
            if (f[31] <= 460.463f) {
                return 0.0f;
            } else {
                if (f[30] <= 152.527f) {
                    return 0.0f;
                } else {
                    return 0.9948751f;
                }
            }
        }
    }
}

static inline float _sos_tree_5(const float* f) {
    if (f[11] <= 784.075f) {
        if (f[31] <= 508.5496f) {
            if (f[34] <= 7.838542f) {
                if (f[28] <= 0.9284151f) {
                    return 0.7916667f;
                } else {
                    return 0.03256705f;
                }
            } else {
                return 0.0f;
            }
        } else {
            if (f[36] <= 6.377155f) {
                return 1.0f;
            } else {
                if (f[26] <= 1.531822f) {
                    return 0.8888889f;
                } else {
                    return 0.0f;
                }
            }
        }
    } else {
        if (f[12] <= 187.3215f) {
            return 0.0f;
        } else {
            if (f[33] <= 1466.037f) {
                if (f[12] <= 228.6575f) {
                    return 0.8658537f;
                } else {
                    return 0.9878127f;
                }
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_6(const float* f) {
    if (f[11] <= 884.46f) {
        if (f[26] <= 1.010592f) {
            if (f[20] <= 5.072596f) {
                return 0.0f;
            } else {
                if (f[24] <= 0.9425987f) {
                    return 0.9375f;
                } else {
                    return 0.0f;
                }
            }
        } else {
            if (f[19] <= 50.47685f) {
                if (f[14] <= 21.4773f) {
                    return 0.01535381f;
                } else {
                    return 0.238806f;
                }
            } else {
                return 0.8f;
            }
        }
    } else {
        if (f[25] <= 0.1380996f) {
            return 0.0f;
        } else {
            if (f[12] <= 378.9398f) {
                if (f[27] <= 0.5498324f) {
                    return 0.9901515f;
                } else {
                    return 0.9465409f;
                }
            } else {
                return 0.0f;
            }
        }
    }
}

static inline float _sos_tree_7(const float* f) {
    if (f[11] <= 858.205f) {
        if (f[1] <= 0.09046014f) {
            if (f[28] <= 0.9282949f) {
                if (f[24] <= 0.9158135f) {
                    return 0.0f;
                } else {
                    return 0.9714286f;
                }
            } else {
                if (f[11] <= 483.56f) {
                    return 0.0139165f;
                } else {
                    return 0.4444444f;
                }
            }
        } else {
            if (f[33] <= 1095.178f) {
                if (f[17] <= 103.0817f) {
                    return 0.0f;
                } else {
                    return 0.1136364f;
                }
            } else {
                if (f[30] <= 133.4422f) {
                    return 0.0f;
                } else {
                    return 1.0f;
                }
            }
        }
    } else {
        if (f[13] <= 0.2171717f) {
            if (f[6] <= 0.64803f) {
                if (f[0] <= 0.85435f) {
                    return 0.9882716f;
                } else {
                    return 0.0f;
                }
            } else {
                return 0.7142857f;
            }
        } else {
            return 0.0f;
        }
    }
}

static inline float _sos_tree_8(const float* f) {
    if (f[30] <= 152.9597f) {
        if (f[26] <= 1.092816f) {
            if (f[27] <= 0.8871168f) {
                if (f[20] <= 5.077414f) {
                    return 0.0f;
                } else {
                    return 0.661157f;
                }
            } else {
                return 0.0f;
            }
        } else {
            if (f[17] <= 67.51171f) {
                if (f[31] <= 551.5204f) {
                    return 0.0f;
                } else {
                    return 0.3684211f;
                }
            } else {
                if (f[15] <= 64.15495f) {
                    return 0.5384615f;
                } else {
                    return 0.01785714f;
                }
            }
        }
    } else {
        if (f[30] <= 174.7965f) {
            if (f[26] <= 2.014273f) {
                if (f[21] <= 421.455f) {
                    return 1.0f;
                } else {
                    return 0.0f;
                }
            } else {
                return 0.0f;
            }
        } else {
            if (f[18] <= 0.1767677f) {
                return 1.0f;
            } else {
                if (f[0] <= -0.43822f) {
                    return 0.8f;
                } else {
                    return 1.0f;
                }
            }
        }
    }
}

static inline float _sos_tree_9(const float* f) {
    if (f[11] <= 858.205f) {
        if (f[31] <= 461.1558f) {
            if (f[9] <= 56.0655f) {
                if (f[6] <= 0.884635f) {
                    return 0.005148005f;
                } else {
                    return 0.3253968f;
                }
            } else {
                return 0.875f;
            }
        } else {
            if (f[4] <= 0.2779262f) {
                if (f[9] <= -34.9073f) {
                    return 0.0f;
                } else {
                    return 0.9361702f;
                }
            } else {
                return 0.0f;
            }
        }
    } else {
        if (f[31] <= 559.9211f) {
            if (f[30] <= 152.527f) {
                return 0.0f;
            } else {
                if (f[30] <= 156.4297f) {
                    return 0.8f;
                } else {
                    return 1.0f;
                }
            }
        } else {
            if (f[34] <= 36.38166f) {
                return 0.0f;
            } else {
                if (f[34] <= 41.51237f) {
                    return 0.9166667f;
                } else {
                    return 0.9985218f;
                }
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
    return sum / 10.0f;
}

/* Mengembalikan 1 jika SOS terdeteksi (proba >= SOS_PROB_THRESHOLD), else 0. */
static inline int sos_predict(const float* f) {
    return (sos_predict_proba(f) >= SOS_PROB_THRESHOLD) ? 1 : 0;
}

#endif  // SOS_MODEL_H
