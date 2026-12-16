function [c,w] = waveform_style(ax)
%WAVEFORM_STYLE Apply the publication axes locally and return colors and widths.
%   [c,w] = waveform_style(ax) styles ordinary MATLAB axes without changing
%   traces, limits, tick values, or root defaults. Give each line its role
%   explicitly, for example plot(ax,t,y,Color=c.primary,LineWidth=w.primary).
%   Call after plotting, or use hold(ax,'on') before plotting.
folder = fileparts(mfilename('fullpath'));
cfg = jsondecode(fileread(fullfile(folder,'..','assets','publication.json')));
c = cfg.waveform;
w = cfg.waveform_layout.width_pt;
if nargin == 0, return; end
for a = reshape(ax,1,[])
    set(a,'Color','w','Box','on','TickDir','in','LineWidth',w.axis, ...
        'FontSize',12,'XColor',c.axis,'YColor',c.axis,'Layer','bottom', ...
        'GridColor',c.grid,'GridAlpha',1,'GridLineStyle','-', ...
        'XGrid','on','YGrid','on','XMinorGrid','off','YMinorGrid','off');
    if isprop(a,'GridLineWidth'), a.GridLineWidth = w.grid; end
end
end
