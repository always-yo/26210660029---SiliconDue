# 芯鉴 SiliconDue｜硬科技投资研究

姓名：________  
学号：________

## 研究问题

2025 年，宇树四足机器人销售收入从上年的 2.31 亿元增至 6.98 亿元，平均售价却下降了 6.27%。销量增长解释了收入变化，但投资经理还需要知道是谁在买，以及同一客户是否再次采购。招股书披露到产品类别，无法据此算出工业巡检客户的复购率。这是本项目选择从技术资料追查到订单、验收和回款记录的原因。[宇树科技招股说明书（上会稿），1-1-198 至 199 页](https://static.sse.com.cn/stock/disclosure/announcement/c/202606/002178_20260602_SU4G.pdf#page=199)

芯鉴面向硬科技基金的投资经理和行业研究员。投资经理提交待核实的问题，研究员登记证据，程序计算经营指标并生成投委会备忘录。委员可以从核验表的每一行查回原句、数据口径和出处，再决定下一轮尽调的范围。

**研究成果**　[宇树科技投资备忘录（PDF）](examples/unitree/IC-Memo.pdf) · [交互版](examples/unitree/memo.html) · [核验底稿](examples/unitree/audit.json)

## 研究方法

两类材料分别保留出处：委托书记录要检验的说法，公开资料提供可比的观测值。宇树案例采用模拟委托书，财务数据取自同一版招股书。六项判断中，三项有据支持，一项与披露数据冲突，两项仍缺少客户记录。例如，B2 在厂商规定的负载下能够连续行走超过四小时，客户现场的有效作业时间还要扣除等待、接管和补能。

行业配置决定检索词和补件优先级。第二个案例使用虚构芯片公司的功耗记录，检验同一套规则能否区分实验室测量与生产现场测量。[团队分工与处理流程](docs/workflow.md)

## 运行

在项目根目录执行以下命令。需要 Python 3.10 或以上版本，核心程序和测试仅使用标准库。Windows 可用 `py` 代替 `python`。

```bash
python run.py --replay
python -m unittest discover -s checks -v
```

首条命令读取已保存的模型选择，重新核验证据并计算全部数值。终端显示本次输出目录，其中 `memo.html` 可在浏览器打开，`memo.md` 为可编辑正文，`audit.json` 保存原句、来源、计算结果和处理记录。

| 运行方式 | 命令 |
|---|---|
| 按固定规则处理宇树案例 | `python run.py` |
| 追加公开检索线索 | `python run.py --mode live` |
| 读取未编号的材料 | `python run.py --raw cases/unitree/narrative.txt` |
| 处理芯片案例 | `python run.py --case cases/silicon/case.json` |
| 查看同一案例两次运行的差异 | `python run.py --previous examples/unitree/audit.json` |
| 复现补件、断网和错误输入 | `python checks/rehearse.py` |

### 本地推理

实测模型为 Qwen2.5-0.5B-Instruct，使用 llama.cpp 的 CPU 服务。启动命令如下，`-m` 后为本机权重路径。[llama.cpp](https://github.com/ggml-org/llama.cpp/releases) · [Qwen 权重](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)

```bash
llama-server -m qwen2.5-0.5b-instruct-q4_k_m.gguf --alias qwen-local --host 127.0.0.1 --port 18765 -c 4096
python run.py --model llama:qwen-local
```

第二条命令在另一个终端执行。使用 Ollama 时，可传入已安装的模型名，程序会连接本机 11434 端口。

## 文件说明

| 路径 | 内容 |
|---|---|
| `run.py`、`silicondue/` | 调度、公开检索、主张核验、财务计算、模型调用和报告排版 |
| `cases/`、`packs/` | 两个案例的原始委托、来源和参数，以及具身智能、半导体的行业配置 |
| `prompts/` | 选句、反方审阅和议程排序的模型指令 |
| `examples/` | 备忘录、交互页面和对应的核验记录 |
| `docs/` | 工作流程图、岗位权限和案例分析 |
| `checks/`、`evidence/` | 测试代码、运行结果、故障处理及版本对比 |

增加标的时，复制相应案例目录，更新委托书与 `case.json` 中的来源、待核命题及观测值。每条观测注明指标、适用范围、单位和出处。新证据到达后，用 `--previous` 对比状态变化。现有财务展示按四足产品设计，迁移到其他行业时须检查计量单位和模型假设。

## AI 的使用与局限

开发阶段使用 AI 辅助查找公开资料、编写程序和设计核验反例。运行时，本地模型可从自由文本中选择待核句子，在缺证或冲突的事项中挑选访谈问题，并给出会议讨论顺序。程序校验返回编号，按已登记的证据判断结果，以确定性代码计算均价、收入变动和回收期。来源登记、投资评级及交易审批由负责人承担。

对五句自由文本的测试中，小模型把两句工作要求也选入了台账。这两句没有获得证据支持，仍需研究员剔除。样本仅含两个案例，尚无基金客户的使用时长或准确率统计。[测试与运行记录](evidence/README.md)
