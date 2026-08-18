package com.erp.mini_erp.repository;

import com.erp.mini_erp.model.Client;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ClientRepository extends MongoRepository<Client, String> {
}