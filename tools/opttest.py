"""
寻优包（opt/）的自动测试：子结构切分、放弃点、D4 变体归一，以及结构级算子 S1/S2/S3/S3b。

    .\.venv\Scripts\python.exe tools\opttest.py

薄包装：真正跑的是 `opt/tests.py` 里的 `main()`。放在 tools 下只是为了让
`tools/run_tests.py` 的五套之外的第六套跟别的套一样能一键带跑——寻优包的用例
不依赖界面，headless 驱动即可。

新增用例的规矩跟复刻项目一致（见 TESTING.md）：任何在 opt/ 里发现并修掉的 bug
都必须补一条 `opt_NN_*` 用例钉住，然后在 TESTING.md 第五节登记一条 OPT-nn。
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from opt import tests  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(tests.main())
