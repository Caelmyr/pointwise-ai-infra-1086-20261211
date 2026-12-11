# RibbonLine

亮面卷材模型输出带正负号的纹带残差。工作台收集同一参考批的两次曝光，生成可带到独立工位的放行卡。工位核对在产带的拍摄范围并写入真实通行凭证、复曝请求或留置记录。

## 本机运行

需要 Python 3.11。以下命令从工程根目录执行，仅使用标准库。

```sh
export PYTHONPATH="$PWD/src"
export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 -m ribbonline --work /tmp/ribbon-demo demo
python3 -m ribbonline --work /tmp/ribbon-demo through training
python3 -m ribbonline --work /tmp/ribbon-demo serve
```

演示在 `training` 班装单曝卡，条带 `fresh` 以残差 `1` 进入放行清单。相同输入重开后使用同一票据。HTTP `GET /receipt?shift=training&strip=fresh`、`GET /through?shift=training` 和 `GET /shift?shift=training` 可以从此目录读回采用记录。

## 参考批和生产链

```sh
python3 -m ribbonline intake examples/reference-plan.json examples/reference-a.json examples/reference-b.json
python3 -m ribbonline readouts gloss examples/reference-plan.json examples/reference-a.json examples/reference-b.json
python3 -m ribbonline audit gloss examples/reference-plan.json examples/reference-a.json examples/reference-b.json
python3 -m ribbonline --work /tmp/ribbon-reference publish adopted single gloss examples/reference-plan.json examples/reference-a.json
python3 -m ribbonline --work /tmp/ribbon-reference export adopted > /tmp/ribbon-card.json
python3 -m ribbonline --work /tmp/ribbon-conveyor import /tmp/ribbon-card.json
python3 -m ribbonline --work /tmp/ribbon-conveyor install training adopted
python3 -m ribbonline --work /tmp/ribbon-conveyor review examples/fresh.json
python3 -m ribbonline --work /tmp/ribbon-conveyor tally training
```

`support` 和 `capture-plan` 查参考条带缺失项及同带拍摄来源。`contact-sheet` 按要求窗口展示每段覆盖；以 `rescan` 提交开着的光学证据留置的新拍摄。`receipt-history` 保留已记录的审查顺序。`grouped-cards` 和 `export-many` 核对可搬运卡的来源。`bench`、`fault-replay`、`layout-grid` 和 `exposure-replay` 重放采样和收件差异。字段及允许的运行边界见 [数据合同](docs/SPEC.md)。

## 空间参考轨

`track-audit examples/track-plan.json examples/track-risk.json` 读取冻结横向范围和分片，有边际摘要、相邻转移和物理缺格。`track-publish` 把参考轨的指纹、定位精度和授权范围签入现有封套。安装后仍使用 `review`、`rescan`、`receipt-history` 和 `through`，生产文件可声明精度要求。

## 容器

`docker compose up --build` 启动端口 `22261` 上的工作台服务。`docker compose exec app python -m ribbonline --work /state demo` 使用卷内的数据演示。
