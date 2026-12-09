// 探针：工程到底加载完没有。
// 返回 { ready, schematics, pages }，供 Python 侧轮询。

const out = { ready: false, schematics: null, pages: null, error: null };

try {
	if (eda.dmt_Project.getReadyState) {
		out.state = eda.dmt_Project.getReadyState();
	}
} catch (e) {
	out.error = String((e && e.message) || e);
}

try {
	out.ready = await eda.dmt_Project.waitForReady(undefined, 2000);
} catch (e) {
	out.error = String((e && e.message) || e);
}

try {
	const list = await eda.dmt_Schematic.getAllSchematicsInfo();
	out.schematics = Array.isArray(list) ? list.length : null;
	if (Array.isArray(list)) {
		out.pages = list.reduce(function (n, s) {
			return n + ((s.page || []).length);
		}, 0);
	}
} catch (e) {
	out.error = String((e && e.message) || e);
}

return out;
