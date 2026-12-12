# 主流 AI 文本检测器：原理剖析与对抗方法研究

调研日期：2026-12-12。范围：市面主流商用检测器（教育、内容、学术三类）+ 公开学术检测方法，给出可复现的对抗思路与硬数据。所有结论附来源链接。

## 1. 结论先行

1. **检测器已经不是“算困惑度”那么简单。** 2023 年的主流是 perplexity/burstiness 统计阈值；2026 年的主流是深度分类器 + 对抗训练 + 混合文本检测 + 过程证据（写作回放、击键）。GPTZero 5.0 明确宣称每个句子被检查数百次，并持续用新模型重训。
2. **规则级改写（同义词替换、加填充词）在 2026 年基本失效。** GPTZero 5.0 model card：Humanized AI reviews 召回 98.20%，UChicago Humanizer 全文召回 95.99%（1% FPR）。最弱的口子是短文本（<50 词，83.08%）和“AI 编辑过的人类文本”（90.20%）。
3. **真正有效的对抗方向有四类**：（a）改变统计指纹而不破坏语义的重写（递归复述、困惑度-突发性整形）；（b）攻击水印/指纹假设（token 重采样、同形字、spoofing）；（c）攻击检测器模型指纹本身（base-model 拼接代理使 Pangram v4 检出率 77%→24%；梯度逃逸 GradEscape）；（d）攻击过程证据链（写作回放、击键、版本历史）。
4. **检测侧也在工程化“证明作者身份”而非只判概率**：Originality.ai 的 writing replay、GPTZero 的多类别（humanized / edited 分类）、Pangram 4 的边界检测。这意味着“最终文本看起来像人”已不足够。
5. **厂商自报准确率普遍不可信**：FTC 2025 判例中，Content at Scale 宣称“98%”被独立测试证伪（通用内容仅 53%）并被勒令撤回宣传；GPTZero / Originality 的数字同样来自厂商自测，非独立评审。

## 2. 工具全景

| 工具 | 定位 | 公开可查的技术信号 |
|---|---|---|
| GPTZero 5.0 | 教育 + 通用，20M+ 用户 | 深度学习分类器；专利 US20260023791A1（多类别：mixed AI writing、humanized text）；2023 perplexity → deep learning → Advanced Scan → mixed class → AI-paraphrased class → polished class 的演进；9 个第三方基准 SOTA |
| Turnitin AI Detection | 学术作业主战场 | 嵌入 Similarity Report，句子级高亮 + 文档级 AI 占比；官方中文页称用 GPT-3 等模型构建的检测器，论文分析为 BERT+CNN 深度学习路线；**无水印表述**，属分类器 + 句子级概率聚合。98% 客户启用，累计 1.3 亿篇、350 万篇被判 ≥80% AI（截至 2023-10-27） |
| Originality.ai | 内容/SEO、出版 | 自研 Transformer（非 BERT），160GB 预训练，ELECTRA 式 generator+discriminator（实际用 discriminator）+ 数百万样本微调；整篇判定 + 独立句级高亮双模型；输出“文本构成百分比”而非置信度；30 语言；两项专利 US 12,253,988 / 12,705,435；明确 “Trained on Adversarial Data”，持续用 Quillbot、Grammarly 做对抗训练；Chrome 扩展提供 writing replay |
| Pangram 4.1 | 深度学习检测器（API/研究） | LM + token embedding + classifier head，token/段级输出 Human / AI-Assisted / AI-Generated 三标签；约百万文档训练；hard negative mining + mirror prompts；arXiv:2607.27183：AUROC 0.9916、FPR 0.0041%、FNR 0.3396%；78 万篇人类文档 FPR 0.009%、52 万篇 AI 文档 FN 0.365%；细粒度编辑与混合共著检测、边界检测 |
| Copyleaks | 企业/教育 | 2015 年起，30+ 语言；官方口径为 ML 分析词汇/句法/语义模式、句子级标注，属语义+句法特征分类器；无公开论文、架构、阈值，缺第三方量化验证（官网被 Cloudflare 403，仅得摘要） |
| Grammarly AI Detector | 免费通用 | 输出“X% 文本看似 AI 生成”及 “Resembles AI text” 子分；仅称“经训练识别 AI 文本”，监督分类器路线，未披露结构/阈值/水印，无公开误报率 |
| Sapling | 写作助手附带检测器 | 免费网页，PDF/Word/截图 OCR、URL 扫描、Chrome 插件、API `POST /api/v1/aidetect`；页面自承 “False positives and negatives may occur”，无公开准确率 |
| Content at Scale / BrandWell | 内容农场（检测器已退场） | 宣称“98% 准确率”被 FTC 2025 行政诉讼认定：独立测试通用内容仅 53%，勒令撤回 AI 检测宣传；产品链 contentatscale.ai → brandwell.ai → moxby.com |
| Winston AI | 教育/内容 | 官网所有路径 HTTP 200 但正文为空，sitemap 仅 `/lander` → Afternic 域名出售页；无学术论文，实质已停运，无可用技术数据 |
| ZeroGPT | 免费在线检测 | 厂商仅有 DeepAnalyse Accuracy Report（正文未取到）；独立研究 DUPE（arXiv:2404.11408）实测其同时高误报高漏报，题材依赖极大 |

> ⚠️ Winston / ZeroGPT 的一手资料本次未取得；Copyleaks / Grammarly / Turnitin / Originality 的参数以厂商自述为主。下面的原理分析基于已抓到的一手页面与学术论文，不编造这些工具的内部实现。

## 3. 检测原理 taxonomy

### 3.1 统计指纹：困惑度与突发性

早期检测器（GPTZero 2023 初版、GPT-2 Output Detector）测量文本的困惑度（perplexity，语言模型对文本的“意外程度”）和突发性（burstiness，句间复杂度方差）。AI 文本通常 perplexity 低、burstiness 低（句子长度和用词分布过于均匀）。这是本地项目 `ai-humanizer` 的模拟检测器所用的四个信号之一，也是可被规则改写直接影响的信号。

局限：非母语写作者、技术文档、模板化文本天然低 perplexity，误报高；GPTZero 的因果错误分析承认曾因 “In conclusion,” 这类模式产生系统性误报。

### 3.2 监督式深度分类

GPTZero 5、Pangram 4、Originality.ai 均为这一类。训练数据包括人类文本、AI 文本、以及专门的 humanized/edited/mixed 类别。检测器输出的是概率与类别，而不是简单阈值。

- GPTZero 的分类演进直接把 “AI paraphrased class” 和 “polished class” 作为独立类别，就是为了吸收改写和润色。其 API 输出为三级：`document_classification`（HUMAN_ONLY / MIXED / AI_ONLY）、`class_probabilities`、`confidence_category`（high/medium/low）；官方说明为 token 化 → 模型输出写作风格“指纹”数值 → 与人类/AI 分布比较 → 决策边界，并明示优先压低误报（宁可漏检不冤枉学生）。2026 的 5.0 论文（arXiv:2602.13042，作者多为员工）称采用层次化多任务架构，11 个第三方基准/18 领域 SOTA。
- Pangram 4 强调 mixed co-authored text 与 boundary detection：能指出文本中哪一段是 AI 写的，而不是全篇一刀切。
- Originality.ai 用对抗数据持续训练，明确点名 Quillbot / Grammarly。

### 3.3 零样本曲率检测：DetectGPT / Fast-DetectGPT

DetectGPT（arXiv:2301.11305，ICML 2023）观察：AI 生成文本在“扰动后概率下降”上呈现特定曲率。Fast-DetectGPT（arXiv:2310.05130，ICLR 2024）用采样代替扰动，检测速度快 340 倍、性能相对提升约 75%。这类方法的价值在于不需要目标模型的训练样本，但需要白盒或至少能查询源模型的概率。

### 3.4 水印与隐藏指纹

arXiv:2301.10226（Kirchenbauer et al., ICML 2023）：在生成时把词表随机分成 green/red 集合，采样时轻微提升 green token 概率；检测时统计 green token 占比并算 p-value。优点是可验证、低误报；缺点是（a）需生成端配合，市面多数 API 不提供；（b）arXiv:2303.11156 证明水印可被 spoofing——无需白盒访问即可推断签名并植入无辜文本。

### 3.5 过程证据：写作回放、击键、版本历史

Originality.ai 的 Chrome 扩展提供 writing replay，把“这段文字是怎么被打出来的”作为作者身份证明。Turnitin 也在往写作过程方向靠。这类证据不分析最终文本，因此任何只改最终文本的 humanizer 都无法绕过；对抗点在于过程本身（见第 5 节）。

## 4. 鲁棒性硬数据（决定性证据）

### 4.1 GPTZero 5.0 model card（2026-11-19 发布记录）

| 攻击数据集 | 召回率 | 样本数 |
|---|---|---|
| Humanized AI reviews | 98.20% | 1,000 |
| AI-edited human reviews | 96.96% | 16,046 |
| Humanized AI-edited reviews | 90.20% | 1,000 |
| UChicago Humanizer（全文）@1% FPR | 95.99% | 7,635 |
| UChicago Humanizer（<50 词）@1% FPR | 83.08% | 331 |
| GEDE Humanized | 100% | 94 |
| MELD（含 Homoglyph 等） | 100% | 31,243 |
| DetectRL multi-attack F1 | 97.15% | — |

对照组 Pangram 4：Humanized AI reviews 78.5%、AI-edited human 58.7%、UChicago Humanizer full 98.93%。

解读：**规则级 humanizer（同义词、填充词、句式扰动）对 GPTZero 5.0 基本无效**；唯一显著弱点是短文本（<50 词 83.08% recall，即约 17% 漏检）和“人类文本被 AI 轻度编辑”的边界情形。GPTZero 官网首页直接写 “Built to catch humanized text — Run it through a humanizer. It still gets caught.”

注意：GPTZero 的 5.0 论文 arXiv:2602.13042 作者多为公司员工，非独立同行评审；上述数字来自厂商自己的 model card，应视为厂商宣称值而非独立验证。厂商自报的另两组数字：high confidence 时人类 99.1% 判人类、AI 98.4% 判 AI；Human reviews FPR 0.00，而 HC3 0.09、RADAR 21.44、Binoculars 2.77、Fast-DetectGPT 19.13（跨基准 FPR 波动极大）。官方承认准确率“文档 > 段落 > 句子”、主要训练于成人英文散文、重度改写文本不在训练分布。

**非母语误报（最强独立实测）**：Liang et al., Patterns 2023（arXiv:2304.02819），7 款检测器、91 篇 TOEFL + 88 篇美国八年级作文：非母语平均 FPR **61.22%**，19.78% 被全部检测器一致误判、97.80% 至少被一款误判；被一致误判文本困惑度显著更低（P=9.74e-5）。用提示词令文本“更像母语者”后 FPR 降至 11.77%（P=9.36e-5）；反向提示使八年级作文误判从 5.19% 升到 56.65%。这证明检测器底层仍依赖“低困惑度≈AI”的偏差，且不因产品化而消失。

**厂商宣称 vs 独立验证（FTC 判例）**：Content at Scale / Workado 宣称“98% 准确率”，FTC 2025 行政诉讼认定独立测试在通用内容上仅 53%，勒令撤回 AI 检测宣传（[FTC 公告](https://www.ftc.gov/news-events/news/press-releases/2025/04/ftc-order-requires-workado-back-artificial-intelligence-detection-claims)）。这是检测行业“数字不可信”的判例级证据。同系 Originality.ai 自测 99%+，但 NBER 汇编数据（Pangram 整理）中改写后 FN 从 0.49% 升到 4.7%，在 0.5% FPR 上限时 FN 达 10%、FP 0.46%；同系竞品 3.0 Turbo 自测 90.2%→98.8%（FP 2.9%→2.8%）。**结论：厂商自报准确率普遍高于独立实测，且对改写高度敏感。**

### 4.2 学术界基准

- **RAID**（ACL 2024，[arXiv:2405.07940](https://arxiv.org/abs/2405.07940)）：6M 生成文本、11 种攻击、8 个领域，结论是所有被测检测器都易被愚弄。
- **DIPPER 改写**（[arXiv:2303.13408](https://arxiv.org/abs/2303.13408)）：对 DetectGPT 的检出率从 70.3% 降到 4.6%（1% FPR）。这是“语义保持的神经改写能击穿统计检测”的最强单条证据。
- **递归复述攻击**（[arXiv:2303.11156](https://arxiv.org/abs/2303.11156)）：多次复述持续降低检测率，文本质量只轻微下降；同论文给出理论上限——最优检测 AUROC 受人类/AI 文本分布 TV 距离约束，分布逼近时上界趋近 0.5。
- **跨语言作者混淆**（EMNLP 2024，[arXiv:2401.07867](https://arxiv.org/abs/2401.07867)）：10×37×11=4070 组攻击，所有语种均可规避，同形字（homoglyph）最强。
- **短文本**（CrisisFake，[arXiv:2609.35821](https://arxiv.org/abs/2609.35821)）：14 组配置 AUROC 仅 0.402–0.517，校准后 0.817，但 7 个表面线索单独就有 0.784。短文本检测本质不可靠。
- **base-model 拼接代理**（[arXiv:2609.31876](https://arxiv.org/abs/2609.31876)）：把目标检测器替换成同家族 base model 的拼接代理，使 Pangram v4 检出率从 77% 掉到 24%——攻击的是检测器“模型指纹”假设，对黑盒 API 也成立。
- **DAMAGE**（[arXiv:2501.03437](https://arxiv.org/abs/2501.03437)，Pangram 作者参与）：系统测 19 款 humanizer 工具，多数检测器失效，且数据增强可跨工具泛化——即“为新 humanizer 补训练”跟不上工具迭代。
- **人工基线**（[ACL 2025](https://aclanthology.org/2025.acl-long.267/)）：非专家多数投票在改写/人性化文本上仍优于多数商用检测器（98.9%）；批量内容农场场景下，人工 + 检索比单看检测器分数更可靠。

### 4.3 检测侧哪些方法仍稳健

1. 语义级水印 + 密码学不可伪造 + 多密钥（SWAN, ACL 2026, [2605.04305](https://arxiv.org/abs/2605.04305)；SemField, [2610.11848](https://arxiv.org/abs/2610.11848)，四种改写下 TPR 88.2–90.4%@1% FPR）。
2. 多特征元分类器：NotAI.AI（EMNLP 2026 Demo, [2603.05617](https://arxiv.org/abs/2603.05617)）融合句级曲率 + 神经分数 + 风格/可读性入 XGBoost，RAID 平衡子集 F1=0.9685。
3. 对抗训练与域泛化：REACT（RAG 攻击者对抗训练，F1 +4.95、ASR −3.66pp，[2605.02374](https://arxiv.org/abs/2605.02374)）、DEER（MoE+RL 路由，OOD F1 +2.92，[2511.01192](https://arxiv.org/abs/2511.01192)）。
4. 重尾校准曲率：T-Detect（2025，[2507.23577](https://arxiv.org/abs/2507.23577)）用 Student-t 归一化替代高斯，RAID/HART AUROC +3.9%。

共同特征：都不是单一信号，都显式建模对抗。弱点也一致——文本越短、领域越偏，越失效。

## 5. 对抗方法研究（按攻击面分层）

### 5.1 文本层：改写与统计整形

- **神经复述（DIPPER 类）**：用另一个 LLM 做语义保持重写。实测把 DetectGPT 从 70.3% 打到 4.6%（1% FPR）。代价是需要一个独立模型，且 GPTZero 5 / Pangram 4 这类专门训练过 humanized class 的检测器能把召回拉回 78–98%。
- **递归复述**：对同一段文本做 2–5 轮改写，每轮都改变 token 分布但不改变语义。arXiv:2303.11156 的实测（DIPPER / LLaMA-2-7B-Chat）：水印 TPR@1%FPR 从 99.3% 降到 9.7%（困惑度仅 +2.2），DetectGPT AUROC 96.5%→25.2%，OpenAI RoBERTa 检测器 100%→60%，检索式检测 100%→<60%；论文还能反向制造“看似 AI”的人类文本。这是目前证据最强的通用绕过手段。
- **语域提示（prompt steering）**：生成时直接要求“更像母语者 / 更文学化 / 更技术化”即可改变检测分布——Liang et al. 的实验中，这一句提示把非母语 FPR 从 61.22% 压到 11.77%，反向提示把八年级作文误判从 5.19% 推到 56.65%。说明检测器对“写作风格语域”高度敏感，生成端控制比事后改写更省力。
- **采样参数控制**：低温/低熵采样、重复惩罚、top-p 调整能从生成端改变统计指纹，比事后改写更接近人类分布。
- **困惑度-突发性整形**：刻意混合长短句、插入不规则标点、局部提高用词稀有度。对纯 PPL 检测器有效，但对深度分类器无效（GPTZero 5 已把 polished class 单独建模）。本地 `ai-humanizer` 就是这个层级的实现，定位应是“低门槛基线”，不是“绕过方案”。
- **同形字 / 字符级扰动**：用 Unicode 相似字符替换（如拉丁 a → 西里尔 а）、插入零宽字符、故意错字。EMNLP 2024 的 4070 组攻击里同形字最强；NDSS 2026（[2509.09112](https://arxiv.org/abs/2509.09112)）用遗传算法引导黑盒字符扰动去除水印。副作用：肉眼可读但复制粘贴、搜索、TTS 可能异常，且 GPTZero MELD 数据集已包含 Homoglyph 攻击、召回 100%。
- **迭代改写（PADBen，[arXiv:2511.00416](https://arxiv.org/abs/2511.00416)）**：检测器对“直接输出”检出 >90%，但多轮迭代改写后灾难性失效；11 个 SOTA 检测器对作者混淆普遍失效，对抄袭规避仍有效。
- **梯度 / RL / 代理攻击**：GradEscape（USENIX Sec'25，[arXiv:2506.08188](https://arxiv.org/abs/2506.08188)）、AuthorMist（[arXiv:2503.08716](https://arxiv.org/abs/2503.08716)）、base-model 拼接代理（[arXiv:2609.31876](https://arxiv.org/abs/2609.31876)，把 Pangram v4 检出率 77%→24%）。这类成本最高（最高 30×），但能针对特定检测器定制。

### 5.2 水印层：去除与伪造

| 攻击 | 方法 | 效果 | 来源 |
|---|---|---|---|
| Watermark Stealing | 用 <$50 API 查询逆向绿/红词表，spoof + scrub | 平均成功率 >80% | ICML 2024, [2402.19361](https://arxiv.org/abs/2402.19361) |
| De-mark | 随机选择探测定红绿表 | 黑盒去除 | ICML 2025, [2410.13808](https://arxiv.org/abs/2410.13808) |
| Smoothing Attack | 概率平滑扰动 | 1.3B–30B、10 种水印均有效 | [2407.14206](https://arxiv.org/abs/2407.14206) |
| CWRA | 跨语往返翻译 | AUC 降至随机 | ACL 2024, [2402.14007](https://arxiv.org/abs/2402.14007) |
| 放射性消除 | TP/WN、CDG-KD 蒸馏 | 去除水印痕迹 | [2502.11598](https://arxiv.org/abs/2502.11598), [2504.17480](https://arxiv.org/abs/2504.17480) |

反制也在升级：伪造痕迹统计检验（[2410.02693](https://arxiv.org/abs/2410.02693)）、多密钥“恰一命中”把伪造率从 87% 压到 1–26%（[2507.07871](https://arxiv.org/abs/2507.07871)）、鲁棒不可伪造签名（[2602.15323](https://arxiv.org/abs/2602.15323)）。

部署障碍决定了水印不是万能：必须掌控解码并保密密钥；开源模型可改解码、量化、合并来移除（[2502.10525](https://arxiv.org/abs/2502.10525)）；短文本统计功效不足；跨语言一致性缺失。

### 5.3 过程证据层：对抗写作回放与击键

Originality.ai 的 writing replay、Turnitin 的过程记录都不分析最终文本，只证明“这段文字是逐字打出来的”。这一层无法用任何文本改写绕过，对抗点只能在过程本身：

- 真实人工分段输入、保留版本历史与草稿，是最直接的方式——因为过程证据本来就是为了区分“人写的”和“粘贴的”。
- 自动化脚本伪造击键/回放属于客户端攻击面，与文本层检测无关，且依赖具体平台的私有协议；公开资料不足，不在本报告的技术拆解范围内。
- 现实结论：当检测方掌握过程证据时，文本层的任何 humanizer 都失去意义；唯一“解法”是改变提交流程本身，而非改变文本。

### 5.4 混合文本：对付边界检测

Pangram 4 能定位 AI 段落边界。对抗思路是把 AI 生成内容拆散，与人工写的段落交错，让每段 AI 片段足够短（利用 <50 词检测最弱的结论）——GPTZero 5 的 Humanizer <50w 召回 83.08% 是最直接的量化依据。但这与“过程证据”冲突：交错写入若靠自动化，仍会留下过程痕迹。

## 6. 对 `ai-humanizer` 项目的启示

当前项目是一个基于规则的词法/句式改写器（同义词、填充词、标点整形），并用四信号本地模型模拟检测分数。**按本报告证据，它只能影响 PPL/burstiness 这类浅层信号，对 GPTZero 5、Pangram 4、Originality.ai 这类对抗训练的分类器基本无效。** 若项目要真正具备实用价值，升级路径按投入从低到高：

1. **诚实定位为“写作辅助 / 风格多样化工具”**，README 明确其不保证绕过任何商业检测器——这反而能作为“目前没有完善工具”的差异化卖点（多数同类工具夸大战果）。
2. **加入神经复述后端**（可插拔，调用用户自备的 LLM API），实现 2–5 轮递归改写，这是唯一对统计检测有实证效果的文本层手段。
3. **增加多检测器基准测试模块**：用公开的 RAID 数据集 + Fast-DetectGPT / DetectGPT 开源实现做本地评测，把“对哪种检测器有效”量化出来，而不是空口宣称。
4. **引入短文本 specialize 路径**：针对 <50 词的检测弱点做专门优化，因为这是数据里唯一稳定的漏洞。
5. **过程证据不碰**：项目应明确不处理 writing replay / 击键记录——那是客户端攻击面，与文本改写无关，在无效方向上投入工程没有回报。

## 7. 参考来源

**厂商一手资料**

- GPTZero 官网 <https://gptzero.me/>；5.0 发布博客 <https://gptzero.me/news/introducing-gptzero-5/>；5.0 model card <https://gptzero.me/research/gptzero-5>；5.0 论文 <https://arxiv.org/abs/2602.13042>（作者多为员工，非独立评审）
- Turnitin AI Detection 官方页与区域站；Copyleaks <https://copyleaks.com/>；Grammarly AI Detector <https://www.grammarly.com/ai-detector>（一手页面部分被 CDN 拦截，仅得摘要）
- Originality.ai <https://originality.ai/> 及 [how-it-works](https://originality.ai/blog/how-does-ai-content-detection-work)（Transformer/ELECTRA 架构、对抗训练、writing replay）；Pangram Labs [how-it-works](https://www.pangram.com/research/how-it-works) 与 [第三方评估汇编](https://www.pangram.com/blog/third-party-pangram-evals)
- Pangram 4 技术报告 <https://arxiv.org/abs/2607.27183>；FTC 对 Workado/Content at Scale 的行政令 <https://www.ftc.gov/news-events/news/press-releases/2025/04/ftc-order-requires-workado-back-artificial-intelligence-detection-claims>

**核心论文（按主题）**

- 统计/似然：GLTR <https://arxiv.org/abs/1906.04043>；DetectGPT <https://arxiv.org/abs/2301.11305>；Fast-DetectGPT <https://arxiv.org/abs/2310.05130>；T-Detect <https://arxiv.org/abs/2507.23577>
- 基准与理论：RAID <https://arxiv.org/abs/2405.07940>；可靠性上限 <https://arxiv.org/abs/2303.11156>
- 改写对抗：DIPPER <https://arxiv.org/abs/2303.13408>
- 水印：Kirchenbauer <https://arxiv.org/abs/2301.10226>；SWAN <https://arxiv.org/abs/2605.04305>；SemField <https://arxiv.org/abs/2610.11848>；Watermark Stealing <https://arxiv.org/abs/2402.19361>；CWRA <https://arxiv.org/abs/2402.14007>
- 鲁棒检测：NotAI.AI <https://arxiv.org/abs/2603.05617>；REACT <https://arxiv.org/abs/2605.02374>；DEER <https://arxiv.org/abs/2511.01192>
- 公平性：非母语误判 <https://arxiv.org/abs/2304.02819>；多语言攻击 <https://arxiv.org/abs/2401.07867>；ZeroGPT 质疑 <https://arxiv.org/abs/2404.11408>
- 对抗工具实测：DAMAGE 19 款 humanizer <https://arxiv.org/abs/2501.03437>；PADBen 迭代改写 <https://arxiv.org/abs/2511.00416>；GradEscape <https://arxiv.org/abs/2506.08188>；AuthorMist <https://arxiv.org/abs/2503.08716>；base-model 代理 <https://arxiv.org/abs/2609.31876>
- 人工基线：<https://aclanthology.org/2025.acl-long.267/>；VUB/ESL 独立实测 <https://link.springer.com/article/10.1007/s40979-026-00226-w>

**调研局限**：Winston AI 官网正文为空、sitemap 仅剩域名出售页，已实质停运；ZeroGPT 厂商技术报告正文未取到；Turnitin / Copyleaks / Grammarly / Originality 的参数为厂商自述、未独立验证；GPTZero 论文作者多为员工，其数字为厂商自报；web_search 端点 404，论文链接经 arXiv 官方页核验。
