# 测试记录：主 Readme 去掉 ToughHydrateOperator 的专门说明

## 基本信息

- 日期时间：2027-01-01 10:45（Asia/Shanghai）
- 执行者：DeepSeek Harness（GLM-5.4）
- 触发原因：用户要求主 Readme 不再强调 `ToughHydrateOperator`，只在实际使用这个算子的地方说明。
  本次只改文档。
- 用户确认：用户原话「关于ToughHydrateOperator的内容，不需要在主Readme中强调了。只需要在相关的
  Python文件、文档、Demo、测试等，真的用的这个算子的地方提及即可。毕竟ToughHydrateOperator不在
  zmlx主线功能上」。
- 关联改动：基于 `fe1ddc622` 的未提交工作树，改动 `README.md`、`zmlx/data/README.md`、
  `CONTRIBUTING.md` 三个文件。
- 基线 / 环境 / 资源设置：不适用（纯文档检查，无计算进程）。

## 改动与影响

- 两份 README 删除「商业软件声明（TOUGH+HYDRATE）」块与许可证节里 `ToughHydrateOperator` 的注记。
- `CONTRIBUTING.md` 删除上一轮加入的 `ToughHydrateOperator` 依赖 TOUGH+HYDRATE 的句子。
- 算子自身的模块文档、`zmlx/operators/ReadMe.md`、AGENTS 说明、Demo、测试与验证文档中的说明全部保留。

## 测试范围与命令

| 批次 | 命令 | 范围 | 结果 |
|---|---|---|---|
| 文本搜索 | `Select-String -Path README.md,zmlx/data/README.md,CONTRIBUTING.md -Pattern ToughHydrateOperator` | 三个文档 | 0 处 |
| README 配对 | `git hash-object README.md zmlx/data/README.md` | 两份 README | 一致（`dad24a6d1ff4e316b2bdad06585d260d2767a92a`） |

未运行 demos 与 verifications（仅文档改动，无运行时变化）。

## 未测试、失败与局限

- 主 Readme 第 18 行与第 169 行仍保留 TOUGH+HYDRATE 的验证对照链接与说明：它们属于验证记录，不是
  `ToughHydrateOperator` 的算子介绍；是否也从主 Readme 去掉待用户确认。

## 结论

- 状态：通过
- 是否满足外部行为不变：是（未改代码）
- 后续动作：改动尚未提交。
