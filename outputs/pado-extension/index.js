var edaEsbuildExportName = (() => {
    async function openPado() {
        return await eda.sys_IFrame.openIFrame('/iframe/index.html', 425, 475, 'pado_agent', {
            title: 'Pado · 检查当前 PCB', grayscaleMask: false, minimizeButton: true
        });
    }
    return {activate() {}, openPado};
})();
