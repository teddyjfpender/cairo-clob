// Keep fixtures on the same Foundry version as the test runner.
use snforge_std::{ContractClass, ContractClassTrait, DeclareResultTrait, declare};
use starknet::ContractAddress;

pub fn declare_class(name: ByteArray) -> ContractClass {
    *declare(name).unwrap().contract_class()
}

pub fn declare_and_deploy(name: ByteArray, calldata: Array<felt252>) -> ContractAddress {
    let (address, _) = declare_class(name).deploy(@calldata).unwrap();
    address
}

pub fn deploy_at(class: ContractClass, address: ContractAddress, calldata: Array<felt252>) {
    class.deploy_at(@calldata, address).unwrap();
}

pub fn declare_and_deploy_at(name: ByteArray, address: ContractAddress, calldata: Array<felt252>) {
    deploy_at(declare_class(name), address, calldata);
}
