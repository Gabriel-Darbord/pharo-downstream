"
I use a method that the planted change removes. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedRemovedMethodTest suite run
```
"
Class {
	#name : 'PlantedRemovedMethodTest',
	#superclass : 'TestCase',
	#category : 'Planted-RemovedMethod',
	#package : 'Planted-RemovedMethod'
}

{ #category : 'tests' }
PlantedRemovedMethodTest >> testDeposit [

	self assert: (PlantedAccount new deposit: 3) equals: 3
]

{ #category : 'tests' }
PlantedRemovedMethodTest >> testTotal [

	| account |
	account := PlantedAccount new.
	account deposit: 3.
	account deposit: 4.
	self assert: account total equals: 7
]
