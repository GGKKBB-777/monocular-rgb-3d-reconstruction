# 单目 RGB 多视角三维重建 · 方案 A

使用一台相机从不同位置采集的 RGB 照片和已知相机参数，重建静止物品的彩色三角网格、稠密点云和逐视角深度。仓库提供 14 组可复现的仿真实验，展示表面纹理、成像尺度和材质对重建的影响。

[离线交互样例](demo.html) · [实验报告](docs/report.md) · [算法与评价方法](docs/method.md) · [14 组指标](benchmarks/metrics.csv)

![仿真真值与方案 A 彩色网格的同步对照](docs/preview.png)

## 先看三维效果

在仓库首页选择 **Code → Download ZIP**，解压后用支持 WebGL 2 的桌面浏览器打开 **demo.html**。也可以单独下载该文件。页面已内置小纸盒的 48 帧照片、相机参数、模型和深度预览，断网也能用。拖动旋转、滚轮缩放、右键平移。切换到「表面误差」查看真值覆盖与模型误差。网页可下载 PLY 网格和点云。

上图展示富纹理纸盒，离线样例使用体积较小的小纸盒数据。要浏览所有物品，请按下文完成全量复现。

## 实验边界与结果

每组 48 张 384 × 384 图像，水平、上方和下方三圈环拍。相机内外参已知，位置使用毫米。场景中仅有一个静止物品，背景均匀。重建程序只接收照片和标定参数，真值单独存放用于评价。未通过多视角一致性检查的表面允许留下缺口。

| 仿真物品 | 完整率 | 准确率 | 平均表面误差 |
| --- | ---: | ---: | ---: |
| 富纹理纸盒 | 95.35% | 99.87% | 0.078 mm |
| 小纸盒 | 76.68% | 98.79% | 0.172 mm |
| 苹果 | 96.31% | 100.00% | 0.043 mm |
| 弱纹理纸盒 | 0.96% | 84.56% | 0.570 mm |
| 透射饮料瓶 | 5.11% | 16.09% | 11.248 mm |

从真值与模型两侧各按面积采样 50,000 点。完整率统计真值点距重建表面不超过 1 mm 的比例，准确率反向统计。平均误差从重建表面量到真值。极小缺口仍可能落在容差内。以上为受控仿真结果，未验证真实相机、复杂背景或多物遮挡。项目不包含 B 系列几何补全。

## 从源码复现

已测试环境为 64 位 Windows、Python 3.12、NumPy 1.26.4、opencv-python-headless 4.10.0.84，以及 Windows .NET Framework 64 位 C# 编译器。仅使用 CPU 计算，浏览器查看模型需要 WebGL 2。代码使用 Windows 的内存统计接口和本地 C# 编译器。

### 1. 安装 Python 依赖

在包含 README.md 的目录打开 PowerShell，依次执行以下命令。首次安装依赖需要联网。

~~~powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

如果系统没有 py 命令，且 python 对应 Python 3.12，可用 python -m venv .venv 创建环境。

### 2. 先跑一个富纹理纸盒

~~~powershell
& .\.venv\Scripts\python.exe -B reproduce.py
~~~

入口会在 build/box 中编译 core.cs、生成 48 帧仿真图像、运行重建并评分。查看 build/box/results/box/ 中的 surface.ply、points.ply 和 metrics.json。原始实验的完整率约为 95.35%。

### 3. 全量复现

~~~powershell
& .\.venv\Scripts\python.exe -B reproduce.py --full
~~~

全量流程会生成 14 组正式实验、3 组对比度增强诊断、逐视角深度图、交互页面与验证记录。建议预留约 1 GB 可用空间。完成后双击 **build/full/index.html**，查看所有模型。保留同目录下的 web、inputs、results 和 tests 等文件夹。src/index.html 是生成页面的模板。

脚本仅在新目录中运行。重复实验时指定新目录，例如在命令末尾加 --output build/repeat01。默认不覆盖已有输出。编译器默认位置为 %WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe。

### 4. 可选验证

全量运行自动执行 verify.py，检查相机投影、几何距离、文件摘要、网格索引和匿名复跑结果。如果希望从新结果生成单文件样例，可执行以下命令。

~~~powershell
& .\.venv\Scripts\python.exe -B src/export_demo.py build/full build/demo.html
~~~

浏览器回归测试另需 Node.js、Playwright 和本机 Chrome。可在 build/full 目录执行 node qa.cjs。对比两次页面渲染时，先运行 node qa_texture.cjs --before 保存基线，再运行 node qa_texture.cjs 比较结果。该检查依赖浏览器版本和渲染环境保持一致。

## 代码索引

| 位置 | 作用 |
| --- | --- |
| [reproduce.py](reproduce.py) | 新建独立运行目录，编译并调度实验 |
| [src/capture.py](src/capture.py) | 生成仿真几何、RGB、相机参数和独立真值 |
| [src/reconstruct.py](src/reconstruct.py) | 图像轮廓约束、法向搜索、匹配筛选和网格生成 |
| [src/core.cs](src/core.cs) | 投影、匹配、光栅化和点到三角面距离的 CPU 实现 |
| [src/evaluate.py](src/evaluate.py) | 几何、颜色、深度和覆盖率评价 |
| [src/publish.py](src/publish.py) | 打包本地查看器数据和汇总指标 |
| [benchmarks](benchmarks) | 原始实验的数值快照、距离曲线及核验记录 |
| [docs](docs) | 算法说明、实验结论与截图 |

完整输入图像和批量生成的网格可从源码重新生成。仓库不包含虚拟环境、预编译程序或批量中间数据。
