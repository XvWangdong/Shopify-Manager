# temp

临时调试目录：存放开发过程中临时脚本和本地运行产生的日志，不属于正式项目代码，可随时清理。

## 文件

- `README.md`：本目录说明
- `lg_test.py`：验证 LangGraph `interrupt` 与恢复（resume）机制的小实验脚本
- `uvicorn.out.log`：本地后端 uvicorn 运行时的标准输出日志
- `uvicorn.err.log`：本地后端运行时的启动/错误日志
- `uvicorn.pid`：本地后端进程 PID 记录，便于脚本停止服务
