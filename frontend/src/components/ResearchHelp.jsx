import React from "react";
import { productLabels } from '../research/productLabels.js';

export default function ResearchHelp({ language, topic, children }) {
  const copy = productLabels[language];
  return <details className="sr-help">
    <summary>{copy.help}</summary>
    <p>{copy[topic]}</p>
    {children}
  </details>;
}
