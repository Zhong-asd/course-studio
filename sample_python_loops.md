# Python 循环与递归学习笔记

## 学习目标
- 解释 **for 循环**如何遍历序列。
- 使用 `range(start, stop)` 生成整数。
- 跟踪循环中变量的变化。
- 解释递归中的基本情况和返回过程。

## For Loop 基础
**for 循环**会依次取出序列中的元素。
`range(start, stop)` 包含 start，不包含 stop。
- 使用循环逐项处理数据。
- 累加前先将 total 初始化为 0。
- 每次迭代都会更新 total。

### 累加示例
```python
total = 0
for number in range(1, 4):
    total += number
print(total)
```
预期输出是 6。
第一轮后 total 为 1。
第二轮后 total 为 3。
第三轮后 total 为 6。

## 递归基础
递归：函数调用自身来解决更小的问题。
- 基本情况避免无限调用。
- 递归调用逐步接近基本情况。
例如：factorial(1) 的结果是 1。
factorial(3) 等于 3 * factorial(2)。

### 学习提醒
课堂中称这一过程为 “Call Stack”：记录尚未返回的调用。
检查缩进，以确定哪些语句属于循环体。
不要把 range 的结束值误认为包含在内。
