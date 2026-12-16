function marker = waveform_marker(nEdge,nWindow)
%WAVEFORM_MARKER Count original samples on one 10-90% edge and in its window.
%   Supply the sample rate in the caption when the marker is 'o'.
validateattributes(nWindow,{'numeric'},{'scalar','integer','positive'});
validateattributes(nEdge,{'numeric'},{'scalar','integer','nonnegative','<=',nWindow});
[~,~,layout] = waveform_style();
s = layout.sampling;
if nEdge < s.sparse_edge
    error('waveform:undersampled','采样点不足，请改用表格或重新采样。');
elseif nEdge < s.dense_edge
    marker = 'o';
elseif nWindow >= s.dense_window
    marker = 'none';
else
    error('waveform:shortWindow','全窗样本不足，请改用原始散点或表格。');
end
end
