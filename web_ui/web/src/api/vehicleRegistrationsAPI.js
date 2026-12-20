import axiosClient from "./axiosClient";

export const listVehicleRegistrations = async ({ status, page = 1, limit = 50 } = {}) => {
  const params = { page, limit };
  if (status) params.status = status;
  const response = await axiosClient.get("/vehicles/admin/registrations", { params });
  return response.data;
};

export const getVehicleRegistration = async (vehicleId) => {
  const response = await axiosClient.get(`/vehicles/admin/registrations/${vehicleId}`);
  return response.data;
};

export const approveVehicleRegistration = async (vehicleId) => {
  const response = await axiosClient.post(`/vehicles/admin/registrations/${vehicleId}/approve`);
  return response.data;
};

export const rejectVehicleRegistration = async (vehicleId, reason) => {
  const response = await axiosClient.post(`/vehicles/admin/registrations/${vehicleId}/reject`, { reason });
  return response.data;
};

export const getVehicleRegistrationDocument = async (vehicleId) => {
  const response = await axiosClient.get(`/vehicles/${vehicleId}/registration-document`);
  return response.data;
};
