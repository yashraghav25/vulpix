import os

def read_tail(filename, n_chars=5000):
    try:
        with open(filename, 'r', encoding='utf-16-le') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(size - n_chars*2, 0))
            print(f.read()[-n_chars:])
    except Exception as e:
        print(e)

read_tail('orchestrator_logs.txt')
