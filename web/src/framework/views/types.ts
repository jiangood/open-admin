import React from 'react';

export interface ViewProps<T> {
  value?: T;
}

export type ViewComponent<T> = React.ComponentClass<ViewProps<T>>;

export type ViewFunctionComponent<T> = React.FC<ViewProps<T>>;
