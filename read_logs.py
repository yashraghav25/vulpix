import os

def read_tail(filename, n_chars=5000):
    try:
        # Try UTF-16 (Windows default for redirection)
        with open(filename, "r", encoding="utf-16-le") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(size - n_chars*2, 0)) # UTF-16 is 2 bytes per char approx
            print(f"--- TAIL OF {filename} (UTF-16) ---")
            print(f.read()[-n_chars:])
    except Exception as e:
        print(f"UTF-16 failed: {e}")
        try:
            # Try UTF-8
            with open(filename, "r", encoding="utf-8") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(size - n_chars, 0))
                print(f"--- TAIL OF {filename} (UTF-8) ---")
                print(f.read()[-n_chars:])
        except Exception as e2:
            print(f"UTF-8 failed: {e2}")

read_tail("orch_logs_2.txt")
