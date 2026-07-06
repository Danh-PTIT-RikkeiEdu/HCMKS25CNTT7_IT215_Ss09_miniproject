from fastapi import FastAPI, HTTPException, status, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Any, Tuple
from datetime import datetime, timezone



app = FastAPI(title="Team Task Management API")



class ApiResponse(BaseModel):
    status_code: int
    message: str
    data: Optional[Any]
    error: Optional[Any]
    timestamp: str
    path: str



class TaskCreateSchema(BaseModel):
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=1)
    assignee: str = Field(min_length=1)
    priority: int = Field(ge=1, le=5)



class TaskStatusUpdateSchema(BaseModel):
    status: str



class TaskPublicResponse(BaseModel):
    id: int
    title: str
    description: str
    assignee: str
    priority: int
    status: str
    created_at: str



tasks_db = [
    {
        "id": 1,
        "title": "Thiet ke database Shop AI",
        "description": "Xay dung bang va toi uu index",
        "assignee": "QuyDev",
        "priority": 1,
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2,
        "title": "Code bo API Authen",
        "description": "Trien khai filter verify JWT token",
        "assignee": "FixerQ",
        "priority": 2,
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]



def get_current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()



def build_success_response(status_code: int, message: str, data: Any, request: Request) -> ApiResponse:
    return ApiResponse(
        status_code=status_code,
        message=message,
        data=data,
        error=None,
        timestamp=get_current_timestamp(),
        path=request.url.path
    )



def build_error_response(status_code: int, message: str, error_detail: str, request: Request) -> dict:
    return ApiResponse(
        status_code=status_code,
        message=message,
        data=None,
        error=error_detail,
        timestamp=get_current_timestamp(),
        path=request.url.path
    ).model_dump()



@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=build_error_response(
            status_code=422,
            message="Lỗi: Dữ liệu đầu vào sai định dạng hoặc thiếu trường bắt buộc!",
            error_detail="ERR-VAL-422: Gateway validation error.",
            request=request
        )
    )



@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    error_code = "ERR-SYS"
    error_msg = exc.detail
    if "||" in exc.detail:
        parts = exc.detail.split("||")
        error_code = parts[0]
        error_msg = parts[1]
    user_message = exc.headers.get("X-User-Message", "Lỗi hệ thống!") if exc.headers else "Lỗi hệ thống!"
    return JSONResponse(
        status_code=exc.status_code,
        content=build_error_response(
            status_code=exc.status_code,
            message=user_message,
            error_detail=f"{error_code}: {error_msg}",
            request=request
        )
    )



@app.exception_handler(Exception)
def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=build_error_response(
            status_code=500,
            message="Lỗi hệ thống nghiêm trọng, vui lòng thử lại sau!",
            error_detail="ERR-SYS-500: Internal Server Error.",
            request=request
        )
    )



def calculate_team_metrics() -> Tuple[int, int, float]:
    total_tasks = len(tasks_db)
    if total_tasks == 0:
        return 0, 0, 0.0
    completed_tasks = sum(1 for task in tasks_db if task["status"] == "done")
    completion_rate = round((completed_tasks / total_tasks) * 100, 2)
    return total_tasks, completed_tasks, completion_rate



@app.get("/tasks", response_model=ApiResponse)
def get_all_tasks(request: Request, status: Optional[str] = None):
    filtered_tasks = tasks_db
    if status:
        filtered_tasks = [task for task in tasks_db if task["status"] == status]
    public_tasks = [TaskPublicResponse(**task).model_dump() for task in filtered_tasks]
    return build_success_response(200, "Lấy danh sách công việc thành công!", public_tasks, request)



@app.get("/tasks/search", response_model=ApiResponse)
def search_tasks(request: Request, keyword: Optional[str] = None, status: Optional[str] = None):
    results = tasks_db
    if status:
        results = [task for task in results if task["status"] == status]
    if keyword:
        keyword_lower = keyword.lower()
        results = [
            task for task in results 
            if keyword_lower in task["title"].lower() or keyword_lower in task["assignee"].lower()
        ]
    public_results = [TaskPublicResponse(**task).model_dump() for task in results]
    data_response = {
        "total": len(public_results),
        "items": public_results
    }
    return build_success_response(200, "Tìm kiếm công việc thành công!", data_response, request)



@app.get("/tasks/analytics/dashboard", response_model=ApiResponse)
def get_dashboard_analytics(request: Request):
    total_tasks, completed_tasks, completion_rate = calculate_team_metrics()
    data_analytics = {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate_percentage": completion_rate
    }
    return build_success_response(200, "Lấy số liệu thống kê hiệu suất nhóm thành công!", data_analytics, request)



@app.get("/tasks/{task_id}", response_model=ApiResponse)
def get_task_detail(task_id: int, request: Request):
    task_find = next((t for t in tasks_db if t.get("id") == task_id), None)
    if task_find is None:
        raise HTTPException(
            status_code=404,
            detail="ERR-TASK-04||Resource missing error: Task not found.",
            headers={"X-User-Message": "Lỗi: Không tìm thấy ID công việc yêu cầu trong hệ thống!"}
        )
    task_dto = TaskPublicResponse(**task_find).model_dump()
    return build_success_response(200, "Lấy chi tiết công việc thành công!", task_dto, request)



@app.post("/tasks", status_code=status.HTTP_201_CREATED, response_model=ApiResponse)
def create_task(task_in: TaskCreateSchema, request: Request):
    title_exists = any(t["title"] == task_in.title for t in tasks_db)
    if title_exists:
        raise HTTPException(
            status_code=400,
            detail="ERR-TASK-01||Task conflict: Title field duplicates an existing record.",
            headers={"X-User-Message": "Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!"}
        )
    max_id = max((t["id"] for t in tasks_db), default=0)
    new_task = {
        "id": max_id + 1,
        "title": task_in.title,
        "description": task_in.description,
        "assignee": task_in.assignee,
        "priority": task_in.priority,
        "status": "todo",
        "created_at": get_current_timestamp()
    }
    tasks_db.append(new_task)
    task_dto = TaskPublicResponse(**new_task).model_dump()
    return build_success_response(201, "Khởi tạo công việc mới thành công!", task_dto, request)



@app.put("/tasks/{task_id}", response_model=ApiResponse)
def update_task_status(task_id: int, status_in: TaskStatusUpdateSchema, request: Request):
    valid_statuses = ["todo", "in_progress", "done"]
    if status_in.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail="ERR-TASK-03||Business logic error: Invalid task status.",
            headers={"X-User-Message": "Lỗi: Trạng thái công việc cập nhật không đúng quy định!"}
        )
    task_find = next((t for t in tasks_db if t.get("id") == task_id), None)
    if task_find is None:
        raise HTTPException(
            status_code=404,
            detail="ERR-TASK-04||Resource missing error: Task not found.",
            headers={"X-User-Message": "Lỗi: Không tìm thấy ID công việc yêu cầu trong hệ thống!"}
        )
    if task_find["status"] == "done":
        raise HTTPException(
            status_code=400,
            detail="ERR-TASK-04||Business logic error: Task is already done.",
            headers={"X-User-Message": "Lỗi: Công việc đã hoàn thành không được phép hạ cấp trạng thái!"}
        )
    task_find["status"] = status_in.status
    task_dto = TaskPublicResponse(**task_find).model_dump()
    return build_success_response(200, "Cập nhật tiến độ công việc thành công!", task_dto, request)