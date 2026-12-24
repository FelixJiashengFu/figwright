# 插画和局部重绘 · Illustration styles

## 先看风格，再决定是否生成

1. 在「画图 → 插画」或「图片工坊 → 局部重绘」打开「浏览风格与提示词」。手机上先点「工具」。
2. 按图文摘要、结构与装置、生命科学或黑白印刷筛选。点选缩略图后，右侧会显示对应的完整提示词。手机上向下滚动即可查看。
3. 编辑描述，例如「一片山毛榉叶，突出叶脉纹理和细齿状叶缘」。插画可以用配色按钮把当前图稿主题的前三个强调色写入草稿。切换主题后，之前插入的色号仍会保留，可直接编辑或删除。黑白风格通常无需加色。
4. 「复制提示词」可把完整文本带到其他工具。「应用」把风格和描述带回面板，按 Esc 或取消会放弃草稿。浏览、复制、应用均不调用模型。
5. 只有点击面板里的绘制或重绘按钮才会发起任务。重绘还会把框选区域作为参考图交给图像模型。离线演示生成的是占位图。

缩略图是随应用提供的 SVG 风格示意，不能预测模型结果。图像模型返回位图。建议在画布中另加可编辑文字和箭头。分子、解剖和装置图需要对照原始资料核查。荧光、等高线和线框风格仅适合概念示意，实测结果请使用原始图像或数据作图。

## Choosing a treatment

Open **Browse styles & prompts** under **Draw → Illustrate** or **Image lab → Redraw**. On narrow screens, open Tools first. Filter the local samples by intended use and select a tile. Edit the subject or redraw instruction and inspect the complete prompt. For a new illustration, the palette button appends the first three accent colours of the figure theme as editable text. Those hex codes stay in the draft if you later change themes.

Copy the prompt for use elsewhere, or choose **Apply** to return the edits to the panel. Escape discards the draft. Browsing and applying are local. Starting a draw or redraw job passes the prompt to the configured image provider. Redraw also includes the selected crop. Offline demo mode uses a placeholder. See [provider configuration](providers.md).

| Use | Style IDs | Example subject |
| --- | --- | --- |
| Graphical abstract | `flat`, `3d`, `collage` | A layered droplet with a clear outer shell |
| Structures and instruments | `isometric`, `blueprint`, `cutaway`, `exploded` | A stack of three optical filters aligned on one axis |
| Conceptual surfaces | `contour`, `wireframe` | A smooth surface with one raised ridge and a shallow basin |
| Molecules | `molecular` | A water molecule with two hydrogen atoms attached to one oxygen |
| Life sciences | `medical`, `watercolor`, `fluorescence` | Three schematic cells with distinct nuclei |
| Monochrome print | `engraving`, `line`, `silhouette` | A beech leaf with fine serrations along its margin |

The gallery uses hand-authored SVG samples. Model output is a bitmap and can vary. Add editable labels and arrows on the canvas and check scientific details against your references. Keep illustrative surfaces and fluorescence graphics distinct from measured data.
