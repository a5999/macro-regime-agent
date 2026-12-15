"""API 키 읽기. 값 뒤에 메모가 붙어 있어도 앞쪽 영숫자 토큰만 쓴다(키 값은 출력하지 않음)."""
import os
import re


def get(name: str) -> str:
    v = os.environ.get(name, "")
    m = re.match(r"\s*([A-Za-z0-9]+)", v)
    if not m:
        raise RuntimeError(f"환경변수 {name}가 없거나 형식이 맞지 않습니다.")
    return m.group(1)
