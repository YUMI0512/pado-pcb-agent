var edaEsbuildExportName = (() => {
    async function openPado() {
        let position = {};
        try {
            const {width, height} = await eda.sys_Window.getViewportSize();
            if (width >= 700 && height >= 535) {
                position = {x: Math.floor(width - 453), y: Math.min(72, Math.floor(height - 519))};
            }
        } catch {
            // Older hosts choose the default dialog position.
        }
        return await eda.sys_IFrame.openIFrame('/iframe/index.html', 425, 475, 'pado_agent', {
            title: 'Pado · 检查当前 PCB', grayscaleMask: false, minimizeButton: true, minimizeStyle: 'collapsed', ...position
        });
    }
    return {activate() {}, openPado};
})();
