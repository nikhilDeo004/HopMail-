from dataclasses import dataclass


@dataclass(frozen=True)
class Scope:
    role: str
    client_id: int | None = None
    department_id: int | None = None

    @property
    def is_admin(self) -> bool:
        return self.role == "Admin"

    @property
    def is_dept_head(self) -> bool:
        return self.role == "DeptHead"


def scope_of(user) -> Scope:
    return Scope(
        role=user.role,
        client_id=user.client_id,
        department_id=user.department_id,
    )


def apply_scope(stmt, model, scope: Scope, client_id: int | None = None):
    """Add WHERE rules to a SQLAlchemy select().
    Admin: no filter, unless client_id is given.
    ClientHead: only their own client.
    DeptHead: only their own client and department.
    The model must have client_id and department_id columns.
    """
    if scope.is_admin:
        return stmt.where(model.client_id == client_id) if client_id else stmt

    stmt = stmt.where(model.client_id == scope.client_id)
    if scope.is_dept_head:
        stmt = stmt.where(model.department_id == scope.department_id)
    return stmt