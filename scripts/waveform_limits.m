function limits = waveform_limits(varargin)
%WAVEFORM_LIMITS Pad the joint range of all visible samples, including references.
%   ylim(ax,waveform_limits(y(inWindow,:),reference(inWindow)))
lo = Inf; hi = -Inf;
for k = 1:nargin
    values = varargin{k};
    validateattributes(values,{'numeric','logical'},{'real'});
    values = double(values(isfinite(values)));
    if isempty(values), continue; end
    lo = min(lo,min(values(:)));
    hi = max(hi,max(values(:)));
end
if lo > hi
    error('waveform:noFiniteSamples','当前窗口缺少有效数据，无法设置纵轴范围。');
end
span = hi-lo;
if span == 0, span = abs(lo); end
if span == 0, span = 1; end
[~,~,layout] = waveform_style();
limits = [lo hi] + span*[-layout.padding(1) layout.padding(2)];
end
