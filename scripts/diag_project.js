// 诊断：工程为什么没加载进工程树。
//
// 用法：python tools\diag.py "<工程路径>"
// 由 diag.py 通过 --args 传入 {"path": "..."}

const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const out = { steps: [] };

async function step(name, fn) {
	try {
		const value = await fn();
		out.steps.push({ name: name, ok: true, value: value });
	} catch (e) {
		out.steps.push({
			name: name,
			ok: false,
			error: String((e && e.message) || e),
			code: e && e.code
		});
	}
}

// 1. 工程列表 / 当前工程
await step('getAllProjectsUuid', function () {
	return eda.dmt_Project.getAllProjectsUuid();
});
await step('getCurrentProjectInfo', function () {
	return eda.dmt_Project.getCurrentProjectInfo();
});

// 2. 就绪状态
await step('getReadyState', function () {
	return eda.dmt_Project.getReadyState ? eda.dmt_Project.getReadyState() : '<无此方法>';
});
await step('waitForReady(20s)', function () {
	return eda.dmt_Project.waitForReady(undefined, 20000);
});

// 3. 尝试用路径显式加载工程
if (args.path) {
	await step('openProject(path)', function () {
		return eda.dmt_Project.openProject(args.path);
	});
	await step('waitForReady after openProject', function () {
		return eda.dmt_Project.waitForReady(undefined, 30000);
	});
}

// 4. 再列一次
await step('getAllSchematicsInfo', function () {
	return eda.dmt_Schematic.getAllSchematicsInfo();
});
await step('getAllSchematicPagesInfo', function () {
	return eda.dmt_Schematic.getAllSchematicPagesInfo();
});
await step('getCurrentSchematicInfo', function () {
	return eda.dmt_Schematic.getCurrentSchematicInfo();
});

return out;
