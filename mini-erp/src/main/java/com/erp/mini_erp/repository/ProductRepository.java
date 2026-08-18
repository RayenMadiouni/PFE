package com.erp.mini_erp.repository;

import com.erp.mini_erp.model.Product;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProductRepository extends MongoRepository<Product, String> {
}