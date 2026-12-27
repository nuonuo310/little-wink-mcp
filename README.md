# Little Wink · 小机表情插件

让 ChatGPT 根据聊天的语境，偶尔发送一张你自己的小尺寸循环动图。不是每句话都发表情，也不会用表情代替必要的回答。

**这里不提供任何表情包。** 你可以使用自己制作或有权使用的 GIF；同时保留原图、原帧和播放时序。透明素材默认为透明显示，白色素材还可自行选择灰色底托。每个人建立并使用自己独立的私有插件。

> 本项目独立开发，不是 OpenAI 官方产品。本项目代码及文档采用 [MIT 许可证](LICENSE)；用户自己添加的素材和第三方标志不在本许可证授权范围内。

## 手机、电脑都可以照这个流程操作

1. 从仓库页面下载 ZIP（GitHub 的 Code → Download ZIP）。不需要自己建立 GitHub 仓库。
2. 在支持 Sites 的 ChatGPT 会话中上传 ZIP 和自己的 GIF（至少一张）。把下面的提示复制给助手，让它代你准备、检查并部署。
3. 部署成功后选择自己的 Little Wink 插件，验证实际清单和动图；再复制[自定义指令](docs/自定义指令.md)。

```text
请用我提供的 Little Wink 源码和 GIF，为我建立自己的小机表情插件。
只使用我本次提供且确认有权使用的 GIF，不重画、不下载他人的表情包。
先读取并校验动图，将素材放入 little-surprises/，设置 stickers.json 的英文 ID、中文名称、分组及适用语境；不确定名称或用途时先问我。
按 README 完成本地检查。插件必须一次只发一张小尺寸原始循环动图，可按素材选择透明或灰色底托。
确认我的账号支持 ChatGPT Sites MCP；只建立独立、仅本人可见的 Site，不用其他人的旧站、原插件或凭据，不公开、不付费。
准备好后先向我确认私有部署。部署成功后核对私有权限并连接新插件，实际调用 list_stickers，确认数量和我提供的素材一致，然后单次测试 send_sticker。
```

如果你的 ChatGPT 没有相应能力，请先停止，不要另开收费服务或把 MCP 匿名公开。不同账户的功能及用量取决于平台，不承诺所有账户都可以部署。详细操作见 [创建自己的插件](docs/部署与验收.md)。

## 想自己编辑配置

1. 把 GIF 放在 `little-surprises/`，使用英文文件名。
2. 按 `stickers.example.json` 修改根目录 `stickers.json`。示例文件名只是说明，不附赠图片。默认为空清单，必须至少填入一张自己的合法 GIF 才能构建。
3. [素材替换、透明与灰底设置](docs/替换素材.md)，[排障](docs/排障.md)。

### 本地检查（开发者或有代码能力的 ChatGPT 助手）
Python 3.10+、Node.js 20+、Pillow；Windows 可把 python3 改成 py -3。
```bash
python3 -m pip install -r requirements.txt
python3 tests/test_template.py
```
自检使用仅在临时目录创建的测试数据，不需要任何你的表情，也不会修改你的素材、生成真实部署产物或访问外网。

准备自己的素材和清单后：
```bash
python3 scripts/build.py
python3 scripts/build.py --private-test
node --test tests/mcp.test.mjs tests/bridge.test.mjs
```
实际部署另行确认。详见[开发与验收说明](docs/验收记录.md)。

## 工作方式
- list_stickers({})：只返回 count 和 stickers（ID、名称、分组、用途），不发图。
- send_sticker({"state":"打招呼"})：只接受当前清单的中文准确名称，示例名称需实际配置后才可用；不接收网址、聊天正文或身份。
- 原 GIF 自包含，显示为 112×112 CSS px 小卡（左侧 16px）；不重新生成大图或静态首帧。
- 日常“一轮最多一张”由自定义指令约定，不是服务端跨轮计数。插件不需要数据库或付费图像 API。
