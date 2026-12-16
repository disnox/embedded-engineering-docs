function [c,w,layout] = waveform_style(ax)
%WAVEFORM_STYLE Return the shared settings and optionally style only these axes.
%   Call after plotting, or use hold(ax,'on') first. Data and limits are intact.
folder = fileparts(mfilename('fullpath'));
cfg = jsondecode(fileread(fullfile(folder,'..','assets','publication.json')));
c = cfg.waveform;
layout = cfg.waveform_layout;
w = layout.width_pt;
if nargin == 0, return; end
fonts = {'Source Han Sans CN','Source Han Sans SC','思源黑体 CN','思源黑体', ...
    'Microsoft YaHei','微软雅黑','Microsoft YaHei UI','PingFang SC','苹方-简'};
font = find(ismember(fonts,listfonts),1);
for a = reshape(ax,1,[])
    if ~isempty(font), a.FontName = fonts{font}; end
    set(a,'Color','w','Box','on','TickDir','in','LineWidth',w.axis, ...
        'FontSize',9,'FontWeight','normal','XColor',c.axis,'YColor',c.axis,'Layer','bottom', ...
        'TitleFontWeight','normal','TitleFontSizeMultiplier',1.15, ...
        'GridColor',c.grid,'GridAlpha',1.0,'GridLineStyle',':', ...
        'XGrid','on','YGrid','on','XMinorGrid','off','YMinorGrid','off');
    if isprop(a,'GridLineWidth'), a.GridLineWidth = w.grid; end
    set([a.Title a.XLabel a.YLabel],'Color',c.text,'FontWeight','normal');
end
end
