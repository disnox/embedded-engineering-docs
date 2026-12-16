function export_waveform(f,filename,kind)
%EXPORT_WAVEFORM Print a PNG at the configured physical size and resolution.
%   export_waveform(f,'step.png','quad') uses the four-panel size.
[~,~,layout] = waveform_style();
kind = validatestring(kind,fieldnames(layout.size_cm));
cm = reshape(layout.size_cm.(kind),1,2);
set(f,'PaperUnits','centimeters','PaperSize',cm,'PaperPosition',[0 0 cm]);
print(f,filename,'-dpng',sprintf('-r%d',layout.dpi));
end
