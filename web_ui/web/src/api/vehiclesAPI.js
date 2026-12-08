import axiosClient from "./axiosClient";

export const getVehicles = async () => {
  const response = await axiosClient.get("/vehicles");
  return response.data;
};

export const updateVehicle = async (vehicleId, payload) => {
  const response = await axiosClient.patch(`/vehicles/${vehicleId}`, payload);
  return response.data;
};

export const getEligibleOwners = async (vehicleId) => {
  const response = await axiosClient.get("/vehicles/eligible-owners", { params: { vehicle_id: vehicleId } });
  return response.data;
};

export const transferVehicleOwnership = async (vehicleId, payload) => {
  const response = await axiosClient.post(`/vehicles/${vehicleId}/transfer-ownership`, payload);
  return response.data;
};

export const getEligibleBorrowers = async (vehicleId) => {
  const response = await axiosClient.get("/vehicles/eligible-borrowers", { params: { vehicle_id: vehicleId } });
  return response.data;
};

export const addVehicleBorrower = async (vehicleId, borrowerId) => {
  const response = await axiosClient.post(`/vehicles/${vehicleId}/borrowers`, { borrower_id: borrowerId });
  return response.data;
};

export const removeVehicleBorrower = async (vehicleId, borrowerId) => {
  const response = await axiosClient.delete(`/vehicles/${vehicleId}/borrowers/${borrowerId}`);
  return response.data;
};
