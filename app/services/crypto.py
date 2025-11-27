import random
import time
from dataclasses import dataclass
from typing import List, Tuple

# ==========================
# BB84 + Eve Simulation 
# ==========================

@dataclass
class BB84Result:
    sifted_key: List[int]
    qber: float
    eve_detected: bool
    kept_fraction: float


def bb84_round(n_qubits: int = 256, eve_present: bool = False, eve_intercept_prob: float = 0.2,
               detection_threshold: float = 0.11) -> BB84Result:
    alice_bits = [random.randint(0, 1) for _ in range(n_qubits)]
    alice_bases = [random.randint(0, 1) for _ in range(n_qubits)]  # 0: Z, 1: X
    bob_bases = [random.randint(0, 1) for _ in range(n_qubits)]

    eve_bases = [random.randint(0, 1) for _ in range(n_qubits)] if eve_present else [0] * n_qubits

    bob_results: List[int] = []

    for i in range(n_qubits):
        a_bit = alice_bits[i]
        a_basis = alice_bases[i]
        b_basis = bob_bases[i]

        eve_intercepts = eve_present and (random.random() < eve_intercept_prob)
        if eve_intercepts:
            e_basis = eve_bases[i]
            if e_basis == a_basis:
                e_measured = a_bit
            else:
                e_measured = random.randint(0, 1)
            if b_basis == e_basis:
                b_measured = e_measured
            else:
                b_measured = random.randint(0, 1)
        else:
            if b_basis == a_basis:
                b_measured = a_bit
            else:
                b_measured = random.randint(0, 1)

        bob_results.append(b_measured)

    sift_positions = [i for i, (ab, bb) in enumerate(zip(alice_bases, bob_bases)) if ab == bb]
    kept_fraction = len(sift_positions) / max(1, n_qubits)

    alice_sifted = [alice_bits[i] for i in sift_positions]
    bob_sifted = [bob_results[i] for i in sift_positions]

    if len(alice_sifted) == 0:
        qber = 0.0
    else:
        errors = sum(1 for a, b in zip(alice_sifted, bob_sifted) if a != b)
        qber = errors / len(alice_sifted)

    eve_detected = qber > detection_threshold
    return BB84Result(sifted_key=alice_sifted, qber=qber, eve_detected=eve_detected, kept_fraction=kept_fraction)


def gather_key_bits(need_bits: int, eve_present: bool, eve_intercept_prob: float,
                     detection_threshold: float = 0.11, max_rounds: int = 50) -> Tuple[List[int], List[str]]:
    logs: List[str] = []
    collected: List[int] = []
    rounds = 0

    while len(collected) < need_bits and rounds < max_rounds:
        rounds += 1
        n_qubits = max(64, (need_bits - len(collected)) * 2)
        result = bb84_round(n_qubits, eve_present=eve_present, eve_intercept_prob=eve_intercept_prob,
                            detection_threshold=detection_threshold)
        logs.append(f"Round {rounds}: qubits={n_qubits}, kept={int(result.kept_fraction*n_qubits)} (~{result.kept_fraction:.2%}), "
                    f"QBER={result.qber:.2%}, eve_detected={result.eve_detected}")
        if not result.eve_detected:
            take = min(len(result.sifted_key), need_bits - len(collected))
            collected.extend(result.sifted_key[:take])
        else:
            logs.append("  Discarding round due to high QBER (possible Eve).")

    if len(collected) < need_bits:
        logs.append("Failed to gather enough key bits within max rounds. Using whatever collected, may cause encryption failure.")

    return collected[:need_bits], logs


# ==========================
# Bit/byte helpers + OTP 
# ==========================

def bits_from_bytes(data: bytes) -> List[int]:
    bits: List[int] = []
    for byte in data:
        for i in range(8):
            bits.append((byte >> (7 - i)) & 1)
    return bits


def bytes_from_bits(bits: List[int]) -> bytes:
    if len(bits) % 8 != 0:
        bits = bits + [0] * (8 - (len(bits) % 8))
    out = bytearray()
    for i in range(0, len(bits), 8):
        val = 0
        for j in range(8):
            val = (val << 1) | bits[i + j]
        out.append(val)
    return bytes(out)


def otp_xor(plaintext: bytes, key_bits: List[int]) -> bytes:
    pt_bits = bits_from_bytes(plaintext)
    if len(key_bits) < len(pt_bits):
        raise ValueError(f"Not enough key bits: need {len(pt_bits)}, have {len(key_bits)}")
    ct_bits = [p ^ k for p, k in zip(pt_bits, key_bits)]
    return bytes_from_bits(ct_bits)


# ==========================
# Secure message wrapper using BB84 + OTP
# ==========================

def secure_exchange(message: str, eve_present: bool, eve_prob: float, detection_threshold: float = 0.11) -> Tuple[str, str, List[str]]:
    logs: List[str] = []
    pt = message.encode("utf-8")
    need_bits = len(pt) * 8

    logs.append(f"Gathering key bits for {need_bits} bits of plaintext...")
    key_bits, bb84_logs = gather_key_bits(need_bits, eve_present=eve_present, eve_intercept_prob=eve_prob,
                                          detection_threshold=detection_threshold)
    logs.extend(bb84_logs)

    try:
        ciphertext = otp_xor(pt, key_bits)
    except ValueError as e:
        logs.append(f"Encryption error: {e}")
        return "", "", logs

    cipher_hex = ciphertext.hex()
    recovered = otp_xor(ciphertext, key_bits)
    try:
        recovered_text = recovered.decode("utf-8")
    except Exception:
        recovered_text = "<decode error>"

    logs.append(f"Plaintext: {message}")
    logs.append(f"Ciphertext (hex): {cipher_hex}")
    logs.append(f"Decrypted: {recovered_text}")

    return cipher_hex, recovered_text, logs
