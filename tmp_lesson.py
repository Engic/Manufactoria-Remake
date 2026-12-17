from opt import lessons
p = lessons.add(
    29, "Ophanim", "fail",
    cause=("纸带单向 + 单读头，比较两个变长数至少 3 趟（复制A / 复制B / 逐位比对），"
           "每趟含回串头绕行 → 理论下界约 6 tick/符号，现机 24.9 是它的 4 倍，"
           "说明现在不是「已到极限」，而是每趟内部还在反复重扫"),
    tip=("重写目标不是省元件而是省趟数：把「回串头」和「复制」合并成同一条环路，"
         "先在无尺寸盘面把 3 趟机的 tick 预算算出来（约 6/符号），再塞 13×13；"
         "不要再用局部算子磨这台 68 件机"),
    evidence="propose 复现 68 件 / 63562 tick 通关；marginal 30.12、fixed_overhead 27.1",
    retry="先在 design.py 里把 3 趟机的 tick 预算模型写出来，验证 6/符号 是否真达得到",
    source="bridge", fail_kind="algo_rewrite_needed",
)
print("lesson:", p)
