# Dashboard design assets

Figwright packages the following assets locally for use without a CDN.

| Asset | Upstream source | License |
| --- | --- | --- |
| [material-icons.svg](material-icons.svg) | [Google Material Icons at `10ecc147`](https://github.com/google/material-design-icons/tree/10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7/src) | [Apache License 2.0](material-license.txt) |
| [docc-icons.svg](docc-icons.svg) | [Swift-DocC-Render icon components at `2b63cab9`](https://github.com/swiftlang/swift-docc-render/tree/2b63cab97d090e61c28cc6c92e26df84a32b97c6/src/components/Icons) | [Apache License 2.0 with Runtime Library Exception](docc-license.txt) and [upstream notice](docc-notice.txt) |
| [docc-tokens.css](docc-tokens.css) | [Swift-DocC-Render color and typography styles at `2b63cab9`](https://github.com/swiftlang/swift-docc-render/tree/2b63cab97d090e61c28cc6c92e26df84a32b97c6/src/styles/core) | [Apache License 2.0 with Runtime Library Exception](docc-license.txt) and [upstream notice](docc-notice.txt) |

The sprites extract the upstream SVG paths into symbols. The token stylesheet adapts Apple's light and dark colors and typography into namespaced CSS variables. The Figwright interface uses those assets with its own panel layout and colors.
