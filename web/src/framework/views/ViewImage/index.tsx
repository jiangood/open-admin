import React from 'react';
import {Image} from 'antd';
import {UrlUtils} from '../../utils';

export class ViewImage extends React.Component {
  static readonly previewGroupProps = {
    preview: {
      scaleStep: 0.3,
    },
  };

  resolveUrl = (v) => {
    const isAbsUrl = v.startsWith('http');
    const isDataUrl = v.startsWith('data:');
    const isObjectName = v.startsWith('public/') || v.startsWith('private/');
    if (isAbsUrl || isDataUrl) {
      return {url: v, thumb: v};
    }
    if (isObjectName) {
      return {
        url: UrlUtils.contextPath('/file/' + v),
        thumb: UrlUtils.contextPath('/file/' + v + '?thumb=1'),
      };
    }
    return {url: UrlUtils.contextPath(v), thumb: UrlUtils.contextPath(v)};
  };

  render() {
    const {value, size = 60, borderRadius = 4, preview = true, previewTitle = '预览图片',
           placeholder, style} = this.props;

    if (!value) {
      return placeholder || null;
    }

    let vs = value;
    if (typeof vs === 'string') {
      vs = vs.split(',');
    }

    const items = vs.map(this.resolveUrl);
    const previewConfig = {
      scaleStep: 0.3,
    };
    if (previewTitle) {
      previewConfig.title = previewTitle;
    }

    return (
      <Image.PreviewGroup preview={previewConfig}>
        {items.map((item) => (
          <Image
            key={item.url}
            src={item.thumb}
            width={size}
            height={size}
            style={{display: 'inline-block', objectFit: 'cover', borderRadius, cursor: preview ? 'pointer' : undefined, ...style}}
            preview={preview ? {src: item.url} : false}
          />
        ))}
      </Image.PreviewGroup>
    );
  }
}
