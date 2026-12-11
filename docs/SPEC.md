# 数据合同

参考计划包含 `campaign`、`station` 和 `cohorts`。工位注册 `line`、正有理数阈值 `guard` 与整数横向范围 `width`。每条标准带只属于一个组。收件页由 `campaign`、`page`、`records` 构成，每项标明 `strip`、`channel`、`take` 和有符号 `residual`。一个真实 `take` 只代表一次曝光。相同页同内容重投可重放，记录顺序没有业务含义。冲突的同条同曝读数整次拒收。保留缺项清单和拆分无关的证据指纹。

放行卡的封套有 `card` 与 `digest`。卡内记录 `code`、`campaign`、`cohort`、`station`、`policy`、`support` 和参考证据 `source`。摘要绑定规范化的卡字段。档案可交到独立工作目录。一张已装用的卡在固定班次中用于相同生产线及证据规程。

生产提交有 `shift`、`line`、`item`。条带 `item` 有 `strip`、必须检查的半开区间 `required`，以及按 `a`、`b` 通道登记的 `exposures`。每次曝光记录实际捕获标识 `source`、该次精确 `residual` 及有效 `spans`。横向区间以毫米格表示，可以重叠或相接。提交必须保存采用卡、来源、落地结果和复核原因。放行有可重开的票据，阈值超出或证据未到有各自的留置理由。

`review` 重放原材料时读已提交记录，调整证据使用 `rescan`。仅待曝光或缺覆盖的未放行条带可以重新检查，新材料需保留原物理窗口并有新捕获标识。历史继续可读；已有票据不重复签发。

空间参考轨的头文件包含 `track` 和 `station`。每页含同一 `track`、`page`、`cells`，每格数据含零起点 `cell`、实体 `sample` 与精确 `residual`。新版放行卡可另外包含 `scope`、`precision` 和 `route`。订单可声明 `(0,1]` 的精度要求。原满精度记录保留兼容性。`outside` 为精度 `1` 的局部授权，`corrected` 为已登记的全幅半精度规程。现场先按卡的业务范围和精度决定能否采用，然后实际核对图像。固定输送流程使用 A、B 两个物理视角。
