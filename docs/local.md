
#### 有问题来QQ群：756741478 群答案：自负的魔方


## 部署前，你需要确保你满足这些条件

1.windows系统
2.至少6G显存的英伟达显卡
3.安装了conda 


#### 如果还没有conda环境，请查看此教程安装  [3分钟快速安装conda](/tutorials/Install_conda)



## 1.配置环境和下载模型
### 首先把项目的压缩包下载下来，这种方式更方便


![alt text](img\本地\gt1.jpg)

### 下载解压后 点击进入项目文件夹

![alt text](img\本地\gt2.jpg)

### 鼠标点击这里输入cmd 接着回车 会出现终端界面

![alt text](img\本地\gt3.jpg)

![alt text](img\本地\gt4.jpg)

![alt text](img\本地\gt5.jpg)


### 接着依次执行下面指令，粘贴运行到那黑不拉几的终端里（如果有梯子建议开一下。下载会更快更稳）
```bash
conda create -n my-neuro python=3.11 -y

conda activate my-neuro


pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128

pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple/

conda install ffmpeg -y

python full-hub/Batch_Download.py
```



## 2.启动后端服务

### 鼠标双击这3个东西 (开启后不要关掉！这几个bat文件是后端服务，需要保持开启状态)

```bash
1.bert.bat

2.ASR.bat

3.TTS.bat
```


## 3.配置API

### 等待上面服务都输出IP后，再打开项目里面的live-2d文件夹：

![alt text](img\本地\gt6.jpg)


进去后，双击打开这个 肥牛.exe 文件

![image](https://github.com/user-attachments/assets/634240ac-da9a-4ada-9a1e-b92762e385f0)



按照箭头指示点击LLM标签，在框选的这三个地方填写你的API信息，修改好了记得点击下面的保存。（支持任何openai格式的api）

<img width="1311" height="857" alt="image" src="https://github.com/user-attachments/assets/84a35e09-37ba-45d0-b516-74b28085d0ce" />


## 关于LLM配置如何获取可以观看此内容：[点我看大模型API配置](/tutorials/api-guide)

