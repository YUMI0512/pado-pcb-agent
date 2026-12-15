var edaEsbuildExportName = (() => {
    async function probe() {
        return await eda.sys_IFrame.openIFrame('/iframe/index.html', 390, 290, 'pado_probe', {
            title: 'Pado · 扩展能力探测', grayscaleMask: false, minimizeButton: true
        });
    }
    return {activate() {}, probe};
})();
