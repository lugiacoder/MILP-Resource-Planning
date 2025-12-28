import pandas as pd
from gurobipy import Model, GRB, quicksum

# Read Excel data
file_path = 'test_data_50.xlsx'
data = pd.read_excel(file_path, sheet_name='data', engine="openpyxl")
# print(data)
# Clean data
data['stn'] = data['stn'].astype(int)

# Extract parameters
stations = data['stn'].values.tolist()
rate = data['rate'].values.tolist()
depreciation = data['depreciation'].fillna(0).tolist()
fixed_cost = data['space_cost'].values.tolist()
stn_space = data['estimated_total_space'].values.tolist()
stn_yield = data['yield'].values.tolist()
shifts = ['day', 'mid', 'night']
shift_costs = [0, 300, 500]
base_salary = 2000
d = 7
D = 48
d_j = 8
rent = 300
Q = 5000  # Available space
p = 50000  # Product unit price
uti_lb = 5

# Initialize Gurobi model
model = Model("Maximize_capacity")

# Define variables
x = model.addVars(stations, shifts, name="x", vtype=GRB.INTEGER, lb=0)  # Workers per station per shift
c_ij = model.addVars(stations, shifts, name="c_ij", lb=0)  # Salary cost per shift
c_i = model.addVars(stations, name="c_i", lb=0)  # Total salary cost per station
A = model.addVars(stations, name="A", vtype=GRB.INTEGER, lb=0)  # Equipment per station
output = model.addVars(range(len(stations)), name="output", lb=0)  # Output per station
z = model.addVar(name="z", lb=0)  # Final production amount
total_space_cost = model.addVar(name="total_space_cost", lb=0)
total_eqp_cost = model.addVar(name="total_eqp_cost", lb=0)
total_salary_cost = model.addVar(name="total_salary_cost", lb=0)
utilization = model.addVars(stations, name="utilization", lb=0)

# Define objective function
model.setObjective(D * output[len(stations)-1] * p - total_salary_cost - total_eqp_cost - total_space_cost, GRB.MAXIMIZE)

# Add constraints
# 1. Equipment capacity
for i in stations:
    for j in shifts:
        model.addConstr(x[i, j] <= A[i], f"Equipment_Constraint_{i}_{j}")

# 2. Total space constraint
model.addConstr(quicksum(stn_space[stations.index(i)] * A[i] for i in stations) <= Q, "Space_Constraint")

# 3. Output consistency across stations
for i in range(len(stations) - 1):
    model.addConstr(output[i] >= output[i + 1] * (1 / stn_yield[i + 1]), f"Output_Consistency_{i}")

# 4. Final station output
model.addConstr(output[len(stations)-1] == quicksum(60 * d_j * d * x[stations[-1], j] * rate[-1] for j in shifts), "Final_Output")

# 5. Output does not exceed capacity
for i in stations:
    # if i != stations[-1]:
    model.addConstr(output[stations.index(i)] <= quicksum(60 * d_j * d * x[i, j] * rate[stations.index(i)] for j in shifts), f"Output_Capacity_{i}")

# 6. Salary costs per shift
for i in stations:
    for j in shifts:
        model.addConstr(c_ij[i, j] == x[i, j] * (base_salary + shift_costs[shifts.index(j)]), f"Salary_Cost_Calculation_{i}_{j}")

# 7. Total salary cost per station
for i in stations:
    model.addConstr(c_i[i] == quicksum(c_ij[i, j] for j in shifts), f"Total_Salary_Cost_{i}")

# 8. Total salary cost
model.addConstr(total_salary_cost == d * D * quicksum(c_i[i] for i in stations), "Total_Salary_Cost")

# 9. Total equipment cost
model.addConstr(total_eqp_cost == quicksum(A[i] * depreciation[stations.index(i)] for i in stations), "Total_Equipment_Cost")

# 10. Total space cost
model.addConstr(total_space_cost == rent * Q, "Total_Space_Cost")

for i in stations:
    model.addConstr(utilization[i] == quicksum(A[i] - x[i, j] for j in shifts))

    model.addConstr(utilization[i] <= uti_lb)


# Optimize the model
model.optimize()

# Output results
if model.status == GRB.OPTIMAL:
    print(f"Optimal Capacity: {model.objVal}")
    print(f"Salary Cost: {total_salary_cost.X}")
    print(f"Equipment cost: {total_eqp_cost.X}")
    print(f"Cost: {total_eqp_cost.X + total_salary_cost.X}")
    results = []
    for i in stations:
        # print('============', utilization[i].X)
        # print(f"Station {i}:")
        # for j in shifts:
        #     print(f"  Shift {j}: {x[i, j].X} workers")
        # print(f"  Equipment: {A[i].X} units")
        results.append({
            "Station": i,
            "Day Shift": x[i, 'day'].X,
            "Mid Shift": x[i, 'mid'].X,
            "Night Shift": x[i, 'night'].X,
            "Equipment": A[i].X,
            "Output": output[stations.index(i)].X,
        })
    results_df = pd.DataFrame(results)
    print(results_df)
    # Save to Excel
    with pd.ExcelWriter(file_path, engine='openpyxl', mode="a", if_sheet_exists="overlay") as writer:
        results_df.to_excel(writer, sheet_name='results', index=False)
        print("Results saved!")
else:
    print("No optimal solution found.")
