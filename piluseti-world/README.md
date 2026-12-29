# Piluseti 世界

1 万个虚构的人，生活在 66 个国家和地区。现实 5 分钟 = 游戏 1 个月，每月出一期《世界日报》。
开局的收入、财富、物价比例参考现实；之后发生的一切（政府、领导人、关税、战争、公司）都由世界自己演化，全部虚构。
这是一个全新的世界，不读取旧版的 exchange.db；网页只用来观察，不能下单。

## 放到 GitHub 上，用手机看

1. 在 github.com 新建一个 **公开（Public）** 仓库，例如 `piluseti-world`。
2. 把这个压缩包里的全部文件传上去（`.github` 文件夹也要传）。
3. 仓库 **Settings → Pages → Build and deployment → Source** 选 **GitHub Actions**。
4. 仓库 **Actions** 页面，选 `world` → **Run workflow**。
5. 一两分钟后，网页地址是 `https://你的用户名.github.io/piluseti-world/`，手机打开后“添加到主屏幕”即可。

重开一个世界：Run workflow 时在 reset 里填 `yes`。

## 在电脑上运行

    python run.py serve

浏览器打开 http://localhost:8000 。只需要 Python 3.9+，不用装任何库。

## 要知道的限制

- 公开仓库意味着网页和代码所有人都能看到（内容是虚构的）。
- GitHub 的定时任务可能迟到或漏跑。日报和 K 线提前算好 6 小时；人物、国家、企业数据是上次运行时的快照。
- 超过约 3 天没运行，中间多出的时间算作“世界暂停”。
- 公开仓库 60 天没有任何动静时，GitHub 会停掉定时任务；到 Actions 页面点一下重新启用即可。
- GitHub 的条款不希望把 Actions 当长期服务器用。每小时跑一两分钟负担很小，但属于灰色地带；
  如果被限制，可以改在任意一台常开的电脑或小服务器上运行 `python run.py serve`。
