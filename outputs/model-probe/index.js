var edaEsbuildExportName = (() => {
    async function openProbe() {
        return await eda.sys_IFrame.openIFrame('/iframe/index.html', 425, 455, 'pado_api_probe',
            {title:'Pado API Probe · 0.5.0',grayscaleMask:false});
    }
    return {activate(){}, openProbe};
})();
